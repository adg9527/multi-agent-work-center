import pika

class AgentLogConsumer:
    def __init__(
            self, 
            host:str = '192.168.79.100',
            port: int = 5672,
            exchange: str = 'amq.topic',
            routing_key: str = 'agent.log',
            username: str = 'guest',
            password: str = 'guest'
        ):
        self.host = host
        self.port = port
        self.exchange = exchange
        self.routing_key = routing_key
        self.username = username
        self.password = password

    def connect(self):
        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                self.host,
                self.port,
                credentials=pika.PlainCredentials(
                    self.username,
                    self.password
                )
            )
        )
        channel = self.connection.channel()
        # amq.* 是 RabbitMQ 内置交换机（durable=true），已存在，无需声明
        if not self.exchange.startswith('amq.'):
            channel.exchange_declare(exchange=self.exchange, exchange_type='topic', durable=True)
        result = channel.queue_declare(queue='', exclusive=True)
        queue_name = result.method.queue
        channel.queue_bind(exchange=self.exchange, queue=queue_name, routing_key=self.routing_key)
        return channel, queue_name

    def callback(self, ch, method, props, body):
        print(f"Received message: {body.decode()}")

    def start(self):
        channel, queue_name = self.connect()
        channel.basic_consume(queue=queue_name, on_message_callback=self.callback, auto_ack=True)
        channel.start_consuming()

    def close(self):
        if hasattr(self, 'connection') and self.connection is not None:
            self.connection.close()
            self.connection = None

if __name__ == "__main__":
    consumer = AgentLogConsumer()
    consumer.start()