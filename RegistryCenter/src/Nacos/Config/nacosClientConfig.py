import os
from pathlib import Path

from dotenv import load_dotenv
from v2.nacos import ClientConfigBuilder, GRPCConfig

# RegistryCenter/.env：按本文件位置定位，从哪个目录运行都能找到
# parents: [0]=Config [1]=Nacos [2]=src [3]=RegistryCenter
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(ENV_FILE)


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"缺少环境变量 {name}：请在 {ENV_FILE} 中配置")
    return value


def createNacosClientConfig():
    return (
        ClientConfigBuilder()
        .server_address(os.getenv("NACOS_SERVER_ADDRESS", "192.168.79.100:8848"))
        .namespace_id(os.getenv("NACOS_NAMESPACE_ID", "public"))
        .username(_require_env("NACOS_USERNAME"))
        .password(_require_env("NACOS_PASSWORD"))
        .log_level("INFO")
        .grpc_config(GRPCConfig(grpc_timeout=5000))  # 毫秒
        .build()
    )
