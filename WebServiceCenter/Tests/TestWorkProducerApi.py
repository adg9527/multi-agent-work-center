"""POST /api/v1/mess/workproducer 接口测试。

不连真实 RabbitMQ：service 里的 WorkModelQueues 换成 MagicMock。
"""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from FasApi.app.services import workMessageQueueService as service_module
from FasApi.main import app
from CommonCenter import settings

URL = "/api/v1/mess/workproducer"


@pytest.fixture
def queues_cls(monkeypatch):
    cls = MagicMock(name="WorkModelQueues")
    monkeypatch.setattr(service_module, "WorkModelQueues", cls)
    return cls


@pytest.fixture
def client(queues_cls):
    # 让服务端异常变成 500 响应，而不是直接抛到测试里
    return TestClient(app, raise_server_exceptions=False)


def test_pushes_question_to_task_queue(client, queues_cls):
    response = client.post(URL, json={"AgentName": "claude", "question": "检查代码"})

    assert response.status_code == 200
    assert response.json() == {"answer": "检查代码 pushed successfully"}
    queues_cls.assert_called_once_with(
        host=settings.RABBITMQ_HOST,
        port=settings.RABBITMQ_PORT,
        queue="task_queue",
        routing_key="task_queue",
        username=settings.RABBITMQ_USERNAME,
        password=settings.RABBITMQ_PASSWORD,
    )
    queues_cls.return_value.send_message.assert_called_once_with("检查代码", "claude")
    queues_cls.return_value.close.assert_called_once()


def test_uses_default_question_when_body_is_empty(client, queues_cls):
    response = client.post(URL, json={})

    assert response.status_code == 200
    queues_cls.return_value.send_message.assert_called_once_with("只检查当前目录的main.py文件", None)


@pytest.mark.parametrize("body", [{"question": 123}, {"question": None}, {"question": "  "}, {"AgentName": ["codex"]}, {"AgentName": "gpt"}])
def test_rejects_wrong_types_without_sending(client, queues_cls, body):
    response = client.post(URL, json=body)

    assert response.status_code == 422
    queues_cls.assert_not_called()


def test_get_is_not_allowed(client):
    assert client.get(URL).status_code == 405


def test_returns_500_and_closes_connection_when_send_fails(client, queues_cls):
    queues_cls.return_value.send_message.side_effect = ConnectionError("RabbitMQ 未启动")

    response = client.post(URL, json={"question": "hi"})

    assert response.status_code == 500
    queues_cls.return_value.close.assert_called_once()
