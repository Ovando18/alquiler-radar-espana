"""Checklist contra golpes de aluguel na Espanha, escrito para quem está chegando do Brasil."""

from __future__ import annotations

# (seção, [(id estável, item, por quê)])
CHECKLIST: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Antes de qualquer pagamento", [
        ("visita", "Visitei o imóvel (ou alguém de confiança visitou, ou fiz videochamada ao vivo andando pelo imóvel).",
         "O golpe mais comum é alugar um imóvel que não existe ou não é de quem anuncia."),
        ("sem-adiantado", "Não paguei nada para \"reservar\" ou \"receber as chaves pelo correio\".",
         "Pedir sinal antes da visita, com chaves enviadas depois, é o roteiro clássico de fraude."),
        ("dono-exterior", "Desconfiei da história do proprietário que \"está fora do país\" e não pode mostrar o imóvel.",
         "É a desculpa mais usada para evitar a visita."),
        ("preco", "Comparei o preço com anúncios parecidos do mesmo bairro em mais de um portal.",
         "Preço muito abaixo do mercado serve de isca."),
    ]),
    ("Conferir o anúncio e quem anuncia", [
        ("imagens", "Fiz busca reversa das fotos (Google Imagens) para ver se aparecem em outro anúncio ou cidade.",
         "Golpistas copiam fotos de anúncios reais."),
        ("nota-simple", "Pedi ou tirei a nota simple do Registro de la Propiedad para confirmar quem é o dono.",
         "Ela mostra o titular do imóvel; o nome deve bater com quem assina o contrato."),
        ("identidade", "Conferi o documento (DNI/NIE ou passaporte) de quem vai assinar e, se for imobiliária, "
                       "se ela existe e tem endereço físico.",
         "Evita contrato assinado por quem não tem direito sobre o imóvel."),
        ("canal", "Mantive a conversa dentro do portal sempre que possível.",
         "Quem quer tirar você do portal logo no início costuma querer fugir das regras dele."),
    ]),
    ("Contrato", [
        ("escrito", "Recebi o contrato por escrito, em espanhol, e li (ou pedi tradução) antes de pagar.",
         "O contrato define prazo, valor, fiança, garantias e quem paga cada conta."),
        ("modalidade", "O contrato diz claramente se é moradia habitual ou temporada, e o prazo bate com o combinado.",
         "A modalidade muda a fiança e os seus direitos."),
        ("inventario", "Pedi inventário de móveis e fotos do estado do imóvel anexados ao contrato.",
         "Protege a devolução da fiança na saída."),
        ("fianza-deposito", "Perguntei onde a fiança será depositada e pedi o comprovante.",
         "Na maioria das comunidades autônomas o proprietário deve depositá-la em um órgão público."),
    ]),
    ("Pagamento", [
        ("transferencia", "Paguei por transferência bancária para conta em nome do proprietário ou da imobiliária, "
                          "nunca por Western Union, MoneyGram, cripto ou cartão-presente.",
         "Esses meios são irreversíveis e difíceis de rastrear."),
        ("recibo", "Guardei recibo de cada pagamento com descrição (fiança, aluguel, garantia).",
         "Comprova o que foi pago e para quê."),
        ("documentos", "Enviei cópia de passaporte ou documentos só depois de confirmar o anúncio, "
                       "com marca d'água (\"apenas para aluguel de ...\").",
         "Documentos enviados a golpistas podem ser usados em outras fraudes."),
    ]),
    ("Se algo der errado", [
        ("denuncia", "Sei que posso registrar denúncia na Policía Nacional ou Guardia Civil e avisar o portal.",
         "A denúncia é necessária para tentar recuperar valores com o banco."),
        ("consulado", "Tenho anotado o contato do Consulado-Geral do Brasil da minha região na Espanha.",
         "O consulado orienta brasileiros em situação de vulnerabilidade."),
    ]),
]


def all_ids() -> list[str]:
    return [item_id for _, items in CHECKLIST for item_id, _, _ in items]
