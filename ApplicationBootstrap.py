# 消费者进程的启动入口：只有这里同时认识 AgentCenter 和 MessageCenter
from AgentCenter import AgentSDKCenter, AgentWorkCenter
from MessageCenter import AgentLogProducer, WorkModelConsumer
from CommonCenter import settings

if __name__ == "__main__":
    agent_name = input("请输入要运行的代理名称: ")
    producer = AgentLogProducer(
        host=settings.RABBITMQ_HOST,
        port=settings.RABBITMQ_PORT,
        username=settings.RABBITMQ_USERNAME,
        password=settings.RABBITMQ_PASSWORD
    )
    consumer = WorkModelConsumer(
        "task_queue", "task_queue",
        host=settings.RABBITMQ_HOST,
        port=settings.RABBITMQ_PORT,
        username=settings.RABBITMQ_USERNAME,
        password=settings.RABBITMQ_PASSWORD
    )
    try:
        center = AgentWorkCenter(AgentSDKCenter(producer))
        consumer.ConsumeWork(agent_name, center)
    finally:
        consumer.close()
        producer.CloseConnection()
