import pika
import sys

class WorkModelQueues():
    def __init__(self,queue:str,routing_key:str,host:str = 'localhost'):
        self.host = host
        self.queue = queue
        self.routing_key = routing_key
        self.message = ''
        self.connection = None
        self.channel = None

    def create_channel(self):
        self.connection = pika.Connection(
            pika.ConnectionParameters(host=self.host)
        )

        self.channel = self.connection.channel()

        self.channel.queue_declare(
            queue=self.queue,
            durable=True,
            arguments={'x-queue-type': 'quorum'}
        )
    
    def send_message(self,message:str):
        self.message = message
        if self.channel is None:
            self.create_channel()
        
        self.channel.basic_publish(
            exchange='',
            routing_key=self.routing_key,
            body=self.message,
            properties=pika.BasicProperties(
                delivery_mode=2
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