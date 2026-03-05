"""설정 로더"""
import os
from pathlib import Path
from typing import Any
import yaml
from dotenv import load_dotenv


class Config:
    """YAML 설정 파일 로더"""

    _instance = None
    _config: dict = {}
    _llm_config: dict = {}
    _security_config: dict = {}
    _input_rules: dict = {}
    _output_rules: dict = {}
    _system_prompt: str = ""

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_configs()
        return cls._instance

    def _load_configs(self):
        """모든 설정 파일 로드"""
        base_path = Path(__file__).parent.parent.parent
        
        # .env 로드
        load_dotenv(base_path / ".env")

        # 메인 설정
        config_path = base_path / "config" / "config.yaml"
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f) or {}

        # LLM 설정
        llm_path = base_path / "config" / "llm.yaml"
        if llm_path.exists():
            with open(llm_path, "r", encoding="utf-8") as f:
                self._llm_config = yaml.safe_load(f) or {}

        # 보안 설정
        security_path = base_path / "config" / "security.yaml"
        if security_path.exists():
            with open(security_path, "r", encoding="utf-8") as f:
                self._security_config = yaml.safe_load(f) or {}

        # 입력 룰
        input_rules_path = base_path / "rules" / "input_rules.yaml"
        if input_rules_path.exists():
            with open(input_rules_path, "r", encoding="utf-8") as f:
                self._input_rules = yaml.safe_load(f) or {}

        # 출력 룰
        output_rules_path = base_path / "rules" / "output_rules.yaml"
        if output_rules_path.exists():
            with open(output_rules_path, "r", encoding="utf-8") as f:
                self._output_rules = yaml.safe_load(f) or {}

        # 시스템 프롬프트
        prompt_path = base_path / "rules" / "system_prompt.md"
        if prompt_path.exists():
            with open(prompt_path, "r", encoding="utf-8") as f:
                self._system_prompt = f.read()

    @property
    def base_path(self) -> Path:
        return Path(__file__).parent.parent.parent

    # 서버 설정
    @property
    def server_host(self) -> str:
        return self._config.get("server", {}).get("host", "0.0.0.0")

    @property
    def server_port(self) -> int:
        return self._config.get("server", {}).get("port", 8080)

    @property
    def debug(self) -> bool:
        return self._config.get("server", {}).get("debug", False)

    # 코드 소스 설정
    @property
    def type_code(self) -> int:
        return self._config.get("code_source", {}).get("type_code", 1)

    @property
    def git_config(self) -> dict:
        return self._config.get("code_source", {}).get("git", {})

    @property
    def local_source_path(self) -> str:
        return self._config.get("code_source", {}).get("local", {}).get("source_path", "")

    # RAG 설정
    @property
    def rag_config(self) -> dict:
        return self._config.get("rag", {})

    @property
    def vector_db_path(self) -> str:
        path = self._config.get("rag", {}).get("db_path", "./storage/vectordb")
        return str(self.base_path / path)

    @property
    def code_rag_config(self) -> dict:
        return self._config.get("rag", {}).get("code_rag", {})

    @property
    def history_rag_config(self) -> dict:
        return self._config.get("rag", {}).get("history_rag", {})

    # 데이터베이스 설정
    @property
    def database_path(self) -> str:
        path = self._config.get("database", {}).get("path", "./storage/cbla.db")
        return str(self.base_path / path)

    # LLM 설정
    @property
    def llm_provider(self) -> str:
        return self._llm_config.get("llm", {}).get("provider", "ollama")

    @property
    def ollama_config(self) -> dict:
        return self._llm_config.get("llm", {}).get("ollama", {})

    @property
    def lmstudio_config(self) -> dict:
        return self._llm_config.get("llm", {}).get("lmstudio", {})

    @property
    def embedding_config(self) -> dict:
        return self._llm_config.get("llm", {}).get("embedding", {})

    # 보안 설정
    @property
    def allowed_ip_ranges(self) -> list:
        return self._security_config.get("network", {}).get("allowed_ip_ranges", [])

    @property
    def auth_enabled(self) -> bool:
        return self._security_config.get("authentication", {}).get("enabled", False)

    # 룰
    @property
    def input_rules(self) -> dict:
        return self._input_rules.get("input_validation", {})

    @property
    def output_rules(self) -> dict:
        return self._output_rules.get("output_validation", {})

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    # 로깅 설정
    @property
    def log_level(self) -> str:
        return self._config.get("logging", {}).get("level", "INFO")

    @property
    def log_file(self) -> str:
        path = self._config.get("logging", {}).get("file", "./logs/cbla.log")
        return str(self.base_path / path)

    # 프로젝트 관리 비밀번호
    @property
    def project_password(self) -> str:
        return os.getenv("PROJECT_PASSWORD", "Rpa123!!!")


# 싱글톤 인스턴스
config = Config()
