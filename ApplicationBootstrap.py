# 消费者进程的启动入口：只有这里同时认识 AgentCenter 和 MessageCenter
import sys

from AgentCenter import AgentSDKCenter
from MessageCenter import AgentLogProducer, WorkModelConsumer
from CommonCenter import settings

if __name__ == "__main__":
    # 执行结果里可能有控制台编码打不出的字符，替换掉，避免消费者因此退出
    sys.stdout.reconfigure(errors="replace")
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
        center = AgentSDKCenter(producer)
        # 名称无效时不能开始消费，否则队列里的任务会被逐条取出并确认，却没有执行
        if agent_name not in center.agents:
            sys.exit(f"未知的 Agent：{agent_name}，可选：{'、'.join(center.agents)}")
        consumer.ConsumeWork(agent_name, center)
    finally:
        consumer.close()
        producer.CloseConnection()
