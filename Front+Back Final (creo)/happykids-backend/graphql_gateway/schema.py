"""
Schema Strawberry GraphQL, reglas de seguridad AST (sin introspección, profundidad
y costo máximos) y extensión de métricas para comprobar eliminación de N+1.
"""
from typing import Any, List, Optional
from graphql import (
    FieldNode,
    FragmentDefinitionNode,
    FragmentSpreadNode,
    GraphQLError,
    InlineFragmentNode,
    OperationDefinitionNode,
    ValidationRule,
)
import strawberry
from strawberry.extensions import SchemaExtension
from strawberry.types import Info

MAX_DEPTH = 5
MAX_COST = 100


class NoIntrospectionRule(ValidationRule):
    def enter_field(self, node: Any, *_args: Any) -> None:
        if node.name.value.startswith("__"):
            self.report_error(
                GraphQLError(
                    "Introspección deshabilitada",
                    nodes=[node],
                    extensions={"code": "INTROSPECTION_DISABLED"},
                )
            )


class DepthAndCostRule(ValidationRule):
    def enter_document(self, node: Any, *args: Any) -> None:
        fragments: dict[str, FragmentDefinitionNode] = {
            d.name.value: d for d in node.definitions if isinstance(d, FragmentDefinitionNode)
        }
        for definition in node.definitions:
            if isinstance(definition, OperationDefinitionNode):
                max_d, cost = self._walk(definition.selection_set, fragments, depth=1, mult=1)
                if max_d > MAX_DEPTH:
                    self.report_error(
                        GraphQLError(
                            f"Consulta excede profundidad máxima ({MAX_DEPTH})",
                            nodes=[definition],
                            extensions={"code": "MAX_DEPTH_EXCEEDED"},
                        )
                    )
                if cost > MAX_COST:
                    self.report_error(
                        GraphQLError(
                            f"Consulta excede costo máximo ({MAX_COST})",
                            nodes=[definition],
                            extensions={"code": "MAX_COST_EXCEEDED"},
                        )
                    )

    def _walk(
        self,
        selection_set: Any,
        fragments: dict[str, FragmentDefinitionNode],
        depth: int,
        mult: int,
    ) -> tuple[int, int]:
        if not selection_set:
            return depth - 1, 0
        max_depth = depth
        total_cost = 0
        for sel in selection_set.selections:
            if isinstance(sel, FieldNode):
                size_arg = next((a for a in (sel.arguments or []) if a.name.value == "size"), None)
                factor = 1
                if size_arg and hasattr(size_arg.value, "value"):
                    try:
                        factor = max(1, min(int(size_arg.value.value), 50) // 10)
                    except ValueError:
                        factor = 5
                total_cost += mult
                sub_d, sub_c = self._walk(sel.selection_set, fragments, depth + 1, mult * factor)
                max_depth = max(max_depth, sub_d)
                total_cost += sub_c
            elif isinstance(sel, InlineFragmentNode):
                sub_d, sub_c = self._walk(sel.selection_set, fragments, depth, mult)
                max_depth = max(max_depth, sub_d)
                total_cost += sub_c
            elif isinstance(sel, FragmentSpreadNode):
                frag = fragments.get(sel.name.value)
                if frag:
                    sub_d, sub_c = self._walk(frag.selection_set, fragments, depth, mult)
                    max_depth = max(max_depth, sub_d)
                    total_cost += sub_c
        return max_depth, total_cost


class MetricsExtension(SchemaExtension):
    def on_operation(self):
        self._ctx = self.execution_context.context
        yield
        
    def get_results(self) -> dict[str, Any]:
        ctx = getattr(self, "_ctx", None) or self.execution_context.context
        if isinstance(ctx, dict):
            val = ctx.get("inventory_calls", 0)
            return {"inventoryBatchCalls": val[0] if isinstance(val, list) else val}
        return {"inventoryBatchCalls": 0}


@strawberry.type
class ProductoDetalle:
    id_prod: str
    nombre: str
    precio: float
    categoria: Optional[str]
    imagen: str


@strawberry.type
class PagoResumen:
    paymentId: str
    status: str
    metodoPago: str
    monto: float
    receiptNumber: Optional[str]


@strawberry.type
class ItemAgregado:
    id_prod: str
    nombreProducto: str
    cantidad: int
    precioUnitario: float
    subtotal: float

    @strawberry.field
    async def producto(self, info: Info) -> Optional[ProductoDetalle]:
        loader = info.context["product_loader"]
        return await loader.load(self.id_prod)


@strawberry.type
class PedidoAgregado:
    orderId: str
    userId: str
    status: str
    total: float
    createdAt: str
    items: List[ItemAgregado]

    @strawberry.field
    async def pago(self, info: Info) -> Optional[PagoResumen]:
        fetcher = info.context["fetch_payment"]
        return await fetcher(self.orderId)


@strawberry.type
class PedidosPaginados:
    items: List[PedidoAgregado]
    page: int
    size: int
    total: int