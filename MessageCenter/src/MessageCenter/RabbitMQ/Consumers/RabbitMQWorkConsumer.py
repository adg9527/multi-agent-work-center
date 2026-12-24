import threading
import asyncio
import time
import pika

class WorkModelConsumer():
    def __init__(self, queue, routing_key, host = '127.0.0.1'):
        self.host = host
        self.queue = queue
        self.routing_key = routing_key
        self.message = ''
        self.connection = None
        self.channel = None
        self.agent_work_center = None

    def create_channel(self):
        # 延迟导入：AgentCenter 的 Runner 会导入 MessageCenter（发日志），
        # 放在模块顶部会形成 MessageCenter ⇄ AgentCenter 循环导入
        from AgentCenter.AgentDispatcher import AgentWorkCenter

        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=self.host)
        )
        self.agent_work_center = AgentWorkCenter()
        self.channel = self.connection.channel()

        self.channel.queue_declare(
            queue=self.queue,
            durable=True,
            arguments={'x-queue-type': 'quorum'}
        )
    
    def ConsumeWork(self,AgenName:str):
        if self.channel is None:
            self.create_channel()
        print(' [*] Waiting for messages. To exit press CTRL+C')

        def callback(ch,method,properties,body):
            print(f"{ch._impl.connection.params.host}->{method.routing_key}：{body.decode()}")
            # asyncio.run(self.agent_work_center.run_agent(AgenName, body.decode()))
            self.agent_work_center.run_agent(AgenName, body.decode())
            ch.basic_ack(delivery_tag=method.delivery_tag)
            
        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(
            queue=self.queue,
            on_message_callback=callback
        )

        self.channel.start_consuming()


    def close(self):
        if self.connection and self.connection.is_open:
                    self.connection.close()

if __name__ == "__main__":
    workModelQueues=WorkModelConsumer('task_queue','task_queue')
    AgentName = input("请输入要运行的代理名称: ")
    workModelQueues.ConsumeWork(AgentName)
    workModelQueues.close()