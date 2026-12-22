import Multiagentworkcenter.AgentCenter.OpenCodeAgent.test.test_run as OpenCode_run
import threading
import asyncio
import time
import pika

class WorkModelConsumer():
    def __init__(self, queue, routing_key, host = 'localhost'):
        self.host = host
        self.queue = queue
        self.routing_key = routing_key
        self.message = ''
        self.connection = None
        self.channel = None
    def create_channel(self):
        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=self.host)
        )

        self.channel = self.connection.channel()

        self.channel.queue_declare(
            queue=self.queue,
            durable=True,
            arguments={'x-queue-type': 'quorum'}
        )
    
    def ConsumeWork(self):
        if self.channel is None:
            self.create_channel()
        print(' [*] Waiting for messages. To exit press CTRL+C')

        def callback(ch,method,properties,body):
            print(f"{ch._impl.connection.params.host}->{method.routing_key}：{body.decode()}")

            asyncio.run(OpenCode_run.run(body.decode()))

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
    workModelQueues.ConsumeWork()
    workModelQueues.close()