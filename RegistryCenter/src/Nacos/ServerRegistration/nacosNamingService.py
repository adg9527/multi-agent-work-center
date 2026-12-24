from v2.nacos import (
    NacosNamingService,
    RegisterInstanceParam,
    DeregisterInstanceParam,
    ListInstanceParam,
    SubscribeServiceParam
)

from Nacos.Config.nacosClientConfig import createNacosClientConfig

class NacosRegistrClient:
    def __init__(self):
        self.client = None

    async def connect(self):
        self.client = await(
            NacosNamingService.create_naming_service(
                createNacosClientConfig()
            )
        )

    async def close(self):
        if self.client is not None:
            await self.client.shutdown()
            self.client = None

    async def registerService(
            self,
            serviceName: str,
            ip: str,
            port: int,
            metadata: dict | None = None,
            group: str = "DEFAULT_GROUP",
    ):
        return await self.client.register_instance(
            request=RegisterInstanceParam(
                service_name=serviceName,
                group_name=group,
                ip=ip,
                port=port,
                weight=1.0,
                cluster_name="DEFAULT",
                metadata=metadata or {},
                enabled=True,
                healthy=True,
                ephemeral=True
            )
        )

    async def discoverService(
            self,
            serviceName: str,
            group: str = "DEFAULT_GROUP"
    ):
        return await self.client.list_instances(
            ListInstanceParam(
                service_name=serviceName,
                group_name=group,
                healthy_only=True,
                subscribe=True
            )
        )

    async def subscribeService(
            self,
            serviceName: str,
            callback,
            group: str = "DEFAULT_GROUP"
    ):
        return await self.client.subscribe(
            SubscribeServiceParam(
                service_name=serviceName,
                group_name=group,
                subscribe_callback=callback
            )
        )

    async def deregisterService(
        self,
        serviceName: str,
        ip: str,
        port: int,
        group: str = "DEFAULT_GROUP"
    ):

        return await self.client.deregister_instance(
            request=DeregisterInstanceParam(
                service_name=serviceName,
                group_name=group,
                ip=ip,
                port=port,
                cluster_name="DEFAULT",
                ephemeral=True
            )
        )