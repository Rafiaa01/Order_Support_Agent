
from src.storage.json_store import JSONStore  # noqa: I001
from src.services.order_services import OrderService


def test_customer_can_get_own_order(tmp_path):
    order_store = JSONStore(
        tmp_path / "orders.json",
        default_factory=list,
    )

    order_store.write([
        {
            "order_id": "ORD-001",
            "customer_id": "CUST-001",
            "order_status": "delivered",
        }
    ])

    service = OrderService(order_store)

    order = service.get_order("ORD-001", "CUST-001")

    assert order is not None
    assert order["order_id"] == "ORD-001"


def test_customer_cannot_get_another_customers_order(tmp_path):
    order_store = JSONStore(
        tmp_path / "orders.json",
        default_factory=list,
    )

    order_store.write([
        {
            "order_id": "ORD-003",
            "customer_id": "CUST-002",
            "order_status": "delivered",
        }
    ])

    service = OrderService(order_store)

    order = service.get_order("ORD-003", "CUST-001")

    assert order is None


def test_customer_can_list_only_own_orders(tmp_path):
    order_store = JSONStore(
        tmp_path / "orders.json",
        default_factory=list,
    )

    order_store.write([
        {
            "order_id": "ORD-001",
            "customer_id": "CUST-001",
        },
        {
            "order_id": "ORD-003",
            "customer_id": "CUST-002",
        },
        {
            "order_id": "ORD-002",
            "customer_id": "CUST-001",
        },
    ])

    service = OrderService(order_store)

    orders = service.list_orders("CUST-001")

    assert len(orders) == 2
    assert all(
        order["customer_id"] == "CUST-001"
        for order in orders
    )
def test_customer_can_get_order_status(tmp_path):
    order_store = JSONStore(
        tmp_path / "orders.json",
        default_factory=list,
    )

    order_store.write([
        {
            "order_id": "ORD-001",
            "customer_id": "CUST-001",
            "order_status": "delivered",
            "created_at": "2026-11-30T10:00:00Z",
            "delivered_at": "2026-12-03T10:00:00Z",
            "items": [],
        }
    ])

    service = OrderService(order_store)

    result = service.get_order_status(
        "ORD-001",
        "CUST-001",
    )

    assert result is not None
    assert result["order_status"] == "delivered"
    assert result["order_id"] == "ORD-001"