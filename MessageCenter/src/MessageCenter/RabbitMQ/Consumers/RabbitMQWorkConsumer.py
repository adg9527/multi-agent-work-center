import threading
import asyncio
import time
import pika

class WorkModelConsumer():
    def __init__(
            self,
            queue: str,
            routing_key: str,
            host: str = '192.168.79.100',
            port: int = 5672,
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

        self.connection = pika.BlockingConnection(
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
    
    def ConsumeWork(self,AgenName:str, agent_work_center):
        if self.channel is None:
            self.create_channel()
        print(' [*] Waiting for messages. To exit press CTRL+C')

        def callback(ch,method,properties,body):
            print(f"{ch._impl.connection.params.host}->{method.routing_key}：{body.decode()}")
            # asyncio.run(self.agent_work_center.run_agent(AgenName, body.decode()))
            agent_work_center.run_agent(AgenName, body.decode())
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
