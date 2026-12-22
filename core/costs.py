"""
Calculadora do custo de entrada de um aluguel na Espanha.

Tudo aqui é ESTIMATIVA editável. Os valores padrão seguem a regra geral da
Ley de Arrendamientos Urbanos (LAU) e devem ser conferidos no contrato:
- fiança legal (fianza): 1 mês na moradia habitual; 2 meses em contrato de temporada
  (uso distinto de vivienda) — LAU art. 36.1;
- garantia adicional: na moradia habitual, no máximo 2 meses — LAU art. 36.5;
- honorários da imobiliária: na moradia habitual, pagos pelo proprietário
  (Ley 12/2023, de vivienda). Em contrato de temporada, pergunte antes.
Valores sem regra conhecida (seguros, contas, mudança) começam em zero.
"""

from __future__ import annotations

from dataclasses import dataclass

from .filters import CONTRACT_TEMP, CONTRACT_VAC


@dataclass
class CostInputs:
    rent: float = 0.0                  # aluguel mensal (€)
    months_upfront: float = 1.0        # meses de aluguel pagos na assinatura
    deposit_months: float = 1.0        # fiança legal (fianza), em meses
    extra_guarantee_months: float = 0.0  # garantia adicional, em meses
    agency_fee: float = 0.0            # honorários de imobiliária (€)
    guarantee_insurance: float = 0.0   # seguro de impagamento / aval bancário (€)
    utilities_setup: float = 0.0       # ligação de luz, água, gás, internet (€)
    moving: float = 0.0                # mudança, móveis, utensílios (€)
    other: float = 0.0                 # outros (€)


@dataclass
class CostLine:
    label: str
    amount: float
    refundable: bool


def default_inputs(contract: str, rent: float) -> CostInputs:
    temporary = contract in (CONTRACT_TEMP, CONTRACT_VAC)
    return CostInputs(rent=rent, months_upfront=1, deposit_months=2 if temporary else 1)


def compute(inp: CostInputs) -> list[CostLine]:
    r = max(inp.rent, 0.0)
    lines = [
        CostLine(f"Aluguel adiantado ({inp.months_upfront:g} mês/meses)", r * inp.months_upfront, False),
        CostLine(f"Fiança legal — fianza ({inp.deposit_months:g} mês/meses)", r * inp.deposit_months, True),
        CostLine(f"Garantia adicional ({inp.extra_guarantee_months:g} mês/meses)", r * inp.extra_guarantee_months, True),
        CostLine("Honorários de imobiliária", inp.agency_fee, False),
        CostLine("Seguro de impagamento / aval bancário", inp.guarantee_insurance, False),
        CostLine("Ligação de contas (luz, água, gás, internet)", inp.utilities_setup, False),
        CostLine("Mudança, móveis e utensílios", inp.moving, False),
        CostLine("Outros", inp.other, False),
    ]
    return [line for line in lines if line.amount > 0]


def totals(lines: list[CostLine]) -> tuple[float, float, float]:
    """(total, recuperável ao sair, não recuperável)."""
    total = sum(x.amount for x in lines)
    refundable = sum(x.amount for x in lines if x.refundable)
    return total, refundable, total - refundable


def warnings(inp: CostInputs, contract: str) -> list[str]:
    out = []
    long_term = contract not in (CONTRACT_TEMP, CONTRACT_VAC)
    if long_term and inp.extra_guarantee_months > 2:
        out.append("Na moradia habitual, a garantia adicional costuma ter teto legal de 2 meses (LAU art. 36.5). "
                   "Pedido acima disso merece desconfiança.")
    if long_term and inp.agency_fee > 0:
        out.append("Na moradia habitual, os honorários da imobiliária são, em regra, do proprietário "
                   "(Ley 12/2023). Pergunte por que estão sendo cobrados de você.")
    if inp.months_upfront > 2:
        out.append("Mais de 2 meses de aluguel adiantado é incomum. Confirme por escrito no contrato.")
    return out
