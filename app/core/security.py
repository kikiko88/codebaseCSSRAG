"""보안 관련 유틸리티"""
import ipaddress
from typing import Optional
from fastapi import Request, HTTPException

from app.core.config import config


def get_client_ip(request: Request) -> str:
    """클라이언트 IP 추출"""
    # X-Forwarded-For 헤더 확인 (프록시 뒤에 있는 경우)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()

    # X-Real-IP 헤더 확인
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip

    # 직접 연결
    if request.client:
        return request.client.host

    return "unknown"


def is_ip_allowed(ip: str) -> bool:
    """IP가 허용 범위에 있는지 확인"""
    if not config.allowed_ip_ranges:
        return True  # 허용 목록이 비어있으면 모두 허용

    try:
        client_ip = ipaddress.ip_address(ip)

        for allowed in config.allowed_ip_ranges:
            try:
                if "/" in allowed:
                    # CIDR 표기
                    network = ipaddress.ip_network(allowed, strict=False)
                    if client_ip in network:
                        return True
                else:
                    # 단일 IP
                    if client_ip == ipaddress.ip_address(allowed):
                        return True
            except ValueError:
                continue

        return False
    except ValueError:
        return False


async def verify_ip_access(request: Request):
    """IP 기반 접근 검증 (의존성 주입용)"""
    client_ip = get_client_ip(request)

    if not is_ip_allowed(client_ip):
        raise HTTPException(
            status_code=403,
            detail="Access denied. Internal network only."
        )

    return client_ip
