import pika
import sys
from pika import PlainCredentials

class WorkModelQueues():
    def __init__(
            self,queue:str,
            routing_key:str,
            host:str = '192.168.79.100',
            port:int = 5672,
            username: str = 'guest',
            password: str = 'guest'
            ):
        self.host = host
        self.port = port
        self.queue = queue
        self.routing_key = routing_key
        self.message = ''
        self.connection = None
        self.channel = None
        self.username = username
        self.password = password

    def create_channel(self):
        self.connection = pika.Connection(
            pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                credentials=pika.PlainCredentials(
                    username=self.username,
                    password=self.password
                )
            )
        )

        self.channel = self.connection.channel()

        self.channel.queue_declare(
            queue=self.queue,
            durable=True,
            arguments={'x-queue-type': 'quorum'}
        )
    
    def send_message(self,message:str,agent_name:str|None = None):
        """agent_name 放在消息头里，指定由哪个 Agent 执行；不传则由消费者决定"""
        self.message = message
        if self.channel is None:
            self.create_channel()
        
        self.channel.basic_publish(
            exchange='',
            routing_key=self.routing_key,
            body=self.message,
            properties=pika.BasicProperties(
                delivery_mode=2,
                headers={'agent': agent_name} if agent_name else None
            )
        )

    def close(self):
        if self.connection and self.connection.is_open:
            self.connection.close()

if __name__ == "__main__":
    workModelQueues=WorkModelQueues('task_queue','task_queue')
    workModelQueues.create_channel()
    while 1:
        message = input("请输入消息:")
        workModelQueues.send_message(message)
    workModelQueues.close()