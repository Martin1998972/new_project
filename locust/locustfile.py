import random
import uuid
from locust import HttpUser, task, between


class Shopper(HttpUser):
    wait_time = between(1, 2)

    def on_start(self):
        self.email = f"{uuid.uuid4().hex[:12]}@test.com"
        creds = {"email": self.email, "password": "pass1234"}
        self.client.post("/register", json=creds, name="/register")
        r = self.client.post("/login", json=creds, name="/login")
        token = r.json().get("token", "") if r.status_code == 200 else ""
        self.headers = {"Authorization": f"Bearer {token}"}

    @task(5)
    def list_products(self):
        self.client.get("/products", name="/products")

    @task(2)
    def place_order(self):
        self.client.post("/orders", headers=self.headers, name="/orders [POST]",
                         json={"product_id": random.randint(1, 100), "quantity": 1})

    @task(1)
    def view_orders(self):
        self.client.get("/orders", headers=self.headers, name="/orders [GET]")
