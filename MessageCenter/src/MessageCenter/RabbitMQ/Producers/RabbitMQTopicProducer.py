import pika

# 具名队列的声明参数，生产者和消费者必须一致。限制长度，避免没人消费时日志无限堆积占满磁盘
NAMED_QUEUE_ARGUMENTS = {'x-max-length': 10000}

class AgentLogProducer:
    def __init__(
            self, 
            host: str='192.168.79.100',
            port: int=5672,
            exchange: str='amq.topic',
            routing_key: str='agent.log',
            username: str='guest',
            password: str='guest'
        ):
        self.host = host
        self.port = port
        self.exchange = exchange
        self.routing_key = routing_key
        self.channel = None
        self.connection = None
        self.username = username
        self.password = password

    def CreateConnection(self):
        self.connection = pika.Connection(
            pika.ConnectionParameters(
                host=self.host, 
                port=self.port,
                credentials=pika.PlainCredentials(
                    username=self.username,
                    password=self.password
                )
            ))
        self.channel = self.connection.channel()
        # amq.* 是 RabbitMQ 内置交换机（durable=true），已存在，无需也不应声明；
        # 自定义交换机才声明，durable 与内置保持一致
        if not self.exchange.startswith('amq.'):
            self.channel.exchange_declare(exchange=self.exchange, exchange_type='topic', durable=True)
        return self.channel
        
    def BindQueue(self, queue: str, routing_key: str | None = None):
        """声明持久化队列并绑定到交换机，保证消费者离线时发布的消息也能被保留。"""
        if self.channel is None:
            self.CreateConnection()
        self.channel.queue_declare(queue=queue, durable=True, arguments=NAMED_QUEUE_ARGUMENTS)
        self.channel.queue_bind(
            exchange=self.exchange,
            queue=queue,
            routing_key=routing_key or self.routing_key
        )

    def PublishLog(self, message):
        if self.channel is None:
            self.CreateConnection()
        self.channel.basic_publish(exchange=self.exchange, routing_key=self.routing_key, body=message)

    def CloseConnection(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
            self.channel = None

if __name__ == "__main__":
    producer = AgentLogProducer()
    
    while True:
        messages = input("请输入日志消息: ")
        producer.PublishLog(messages)