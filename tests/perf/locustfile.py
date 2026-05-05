"""
性能测试 Locust 脚本
测试总监维护
"""
from locust import HttpUser, task, between


class CMDBUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        """登录获取token"""
        # response = self.client.post("/api/v1/auth/login", json={
        #     "username": "admin",
        #     "password": "admin123"
        # })
        # self.token = response.json()["data"]["token"]
        pass

    @task(5)
    def get_ci_list(self):
        """获取CI列表 - 高频操作"""
        # self.client.get("/api/v1/cis", headers={"Authorization": f"Bearer {self.token}"})
        pass

    @task(2)
    def get_ci_detail(self):
        """获取CI详情"""
        pass

    @task(1)
    def create_ci(self):
        """创建CI - 低频操作"""
        pass

    @task(2)
    def get_topology(self):
        """获取拓扑图"""
        pass
