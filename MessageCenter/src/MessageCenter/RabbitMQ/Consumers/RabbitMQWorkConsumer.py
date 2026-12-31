import logging

import pika

logger = logging.getLogger(__name__)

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
        self.message = ""
        self.connection = None
        self.channel = None
        self.username = username
        self.password = password

    def create_channel(self):

        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                host=self.host,
                port=self.port,
                heartbeat=0,    # Agent 运行期间不处理心跳，开着会被 RabbitMQ 断开，导致任务重复执行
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
    
    @staticmethod
    def _agent_for(properties, default: str) -> str:
        """任务提交时指定了 Agent 就用指定的，否则用消费者自己的"""
        headers = getattr(properties, "headers", None) or {}
        return headers.get("agent") or default

    def ConsumeWork(self,AgenName:str, agent_work_center):
        if self.channel is None:
            self.create_channel()
        print(' [*] Waiting for messages. To exit press CTRL+C')

        def callback(ch,method,properties,body):
            # 非 UTF-8 的消息也不能让消费者退出
            question = body.decode(errors="replace")
            print(f"{self.host}->{method.routing_key}：{question}")
            # asyncio.run(self.agent_work_center.run_agent(AgenName, body.decode()))
            try:
                result = agent_work_center.run_agent(self._agent_for(properties, AgenName), question)
            except Exception as e:
                # 不能让一条任务的异常终止整个消费者；任务仍会 ack，避免反复重试同一个错误
                logger.exception("任务执行失败：%s", question)
                result = f"执行失败 {type(e).__name__}: {e}"
            ch.basic_ack(delivery_tag=method.delivery_tag)
            print(f" [x] 执行结果：{result}")
            self.message = question
            
        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(
            queue=self.queue,
            on_message_callback=callback
        )

        self.channel.start_consuming()
        return self.message

    def ConsumeOne(self, AgenName: str, agent_work_center):
        """从队列取一条消息交给 Agent 执行并 ack，返回 run_agent 的结果；队列为空时返回 None。"""
        if self.channel is None:
            self.create_channel()
        method, properties, body = self.channel.basic_get(queue=self.queue, auto_ack=False)
        if method is None:
            return None
        question = body.decode(errors="replace")
        logger.info("%s->%s：%s", self.host, self.routing_key, question)
        result = agent_work_center.run_agent(self._agent_for(properties, AgenName), question)
        self.channel.basic_ack(delivery_tag=method.delivery_tag)
        self.message = question
        return result

    def close(self):
        if self.connection and self.connection.is_open:
            self.connection.close()
