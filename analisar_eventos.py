"""Analisa registros locais de autenticação em um CSV normalizado."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

CAMPOS = ("timestamp", "servico", "origem", "destino", "conta", "resultado")
SERVICOS = {"FTP", "WEB", "SMB"}
RESULTADOS = {"falha", "sucesso"}
JANELA_MINUTOS = 5
FALHAS_POR_CONTA = 3
CONTAS_DISTINTAS = 3


@dataclass(frozen=True)
class Evento:
    instante: datetime
    conta: str
    resultado: str


def analisar(arquivo):
    grupos = defaultdict(list)
    total_eventos = 0

    with arquivo.open(encoding="utf-8-sig", newline="") as entrada:
        leitor = csv.DictReader(entrada, strict=True)
        if leitor.fieldnames != list(CAMPOS):
            raise ValueError("cabeçalho esperado: " + ",".join(CAMPOS))

        for linha in leitor:
            try:
                if None in linha or any(not linha[campo] for campo in CAMPOS):
                    raise ValueError("colunas vazias ou excedentes")
                instante = datetime.fromisoformat(linha["timestamp"])
                if instante.utcoffset() is None:
                    raise ValueError("timestamp sem fuso horário")
                instante = instante.astimezone(timezone.utc)
                servico = linha["servico"]
                resultado = linha["resultado"]
                if servico not in SERVICOS or resultado not in RESULTADOS:
                    raise ValueError("serviço ou resultado desconhecido")
            except ValueError as erro:
                raise ValueError(f"linha {leitor.line_num}: {erro}") from erro

            janela = instante.replace(
                minute=instante.minute // JANELA_MINUTOS * JANELA_MINUTOS,
                second=0,
                microsecond=0,
            )
            grupo = (janela, servico, linha["origem"], linha["destino"])
            grupos[grupo].append(Evento(instante, linha["conta"], resultado))
            total_eventos += 1

    relatorio = []
    for (janela, servico, origem, destino), eventos in sorted(grupos.items()):
        contexto = f"{janela:%Y-%m-%d %H:%M} UTC | {servico} | {origem} → {destino}"
        falhas_por_conta = Counter()
        primeira_repeticao = {}
        sucessos_posteriores = {}

        for evento in sorted(eventos, key=lambda registro: registro.instante):
            if evento.resultado == "falha":
                falhas_por_conta[evento.conta] += 1
                if falhas_por_conta[evento.conta] == FALHAS_POR_CONTA:
                    primeira_repeticao[evento.conta] = evento.instante
            elif evento.conta in primeira_repeticao:
                if evento.instante > primeira_repeticao[evento.conta]:
                    sucessos_posteriores.setdefault(evento.conta, evento.instante)

        for conta in sorted(primeira_repeticao):
            relatorio.append(
                f"{contexto} | Falhas repetidas em {conta}: {falhas_por_conta[conta]}"
            )
            if conta in sucessos_posteriores:
                sucesso = sucessos_posteriores[conta]
                relatorio.append(
                    f"{contexto} | Sucesso após falhas em {conta} às {sucesso:%H:%M:%S} UTC"
                )

        if len(falhas_por_conta) >= CONTAS_DISTINTAS:
            relatorio.append(
                f"{contexto} | Falhas distribuídas: "
                f"{sum(falhas_por_conta.values())} falhas em {len(falhas_por_conta)} contas"
            )

    return total_eventos, relatorio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", type=Path, help="caminho do CSV local")
    args = parser.parse_args()
    try:
        total, relatorio = analisar(args.arquivo)
    except (OSError, ValueError, csv.Error) as erro:
        parser.error(str(erro))

    print(f"Eventos analisados: {total}")
    for linha in relatorio:
        print(linha)


if __name__ == "__main__":
    main()
