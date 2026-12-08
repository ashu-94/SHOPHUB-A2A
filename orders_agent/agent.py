from orders_agent.tools import OrdersTools


class OrdersAgent:

    async def execute(
        self,
        operation: str,
        arguments: dict,
        authorization: str
    ) -> dict:

        tools = OrdersTools(authorization)

        if operation == "list_orders":

            orders = await tools.list_orders(
                status=arguments.get("status")
            )

            return {
                "status": True,
                "data": orders
            }

        elif operation == "lookup_order":

            order_id = arguments.get("order_id")

            if order_id is None:
                return {
                    "status": False,
                    "message": "Order ID is required"
                }

            return await tools.lookup_order(order_id)

        return {
            "status": False,
            "message": "Unsupported operation"
        }