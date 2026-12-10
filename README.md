# Auditoria de autenticação em FTP, Web e SMB

Estudo para o desafio **Simulando um Ataque de Brute Force de Senhas com Medusa e Kali Linux**, do bootcamp AWS: Cibersegurança da DIO. O projeto segue a modalidade de estudo documentado e reproduz a análise defensiva dos três cenários com eventos fictícios.

## O que procurei nos registros

| Padrão | O que caracteriza a atividade | O que a equipe de defesa consegue observar |
| --- | --- | --- |
| Adivinhação de senha | Tentativas repetidas de descobrir a senha de uma conta | Falhas concentradas na mesma conta. Uma tarefa automática com credencial desatualizada pode produzir sinal semelhante. |
| Password spraying | Adivinhação de poucas senhas em várias contas | Falhas distribuídas entre contas. Sem coletar senhas, esse padrão levanta uma hipótese que precisa de contexto adicional. |
| Credential stuffing | Reutilização de pares de credenciais expostos anteriormente | Falhas e acessos em várias contas. A confirmação exige evidência independente de reutilização ou exposição. |

A enumeração de contas busca descobrir quais identidades existem. Um formulário que retorna mensagens diferentes para usuário inexistente e senha incorreta pode expor essa informação. No próprio serviço, a equipe pode verificar se mensagens, códigos de resposta e tempos variam sistematicamente entre essas condições. O MITRE ATT&CK organiza as técnicas de tentativa de credenciais sob [T1110](https://attack.mitre.org/techniques/T1110/). A OWASP descreve contramedidas para [mensagens de autenticação e limitação de tentativas](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

## Ambiente e método

O laboratório proposto pela DIO usa Kali Linux e alvos educacionais como Metasploitable 2 e DVWA. Neste projeto, os padrões foram representados em um CSV criado para o exercício. A execução prática foi feita com Python local, sobre o arquivo, sem VMs, requisições de rede ou tentativas de autenticação. Kali Linux, Medusa e os serviços do enunciado fazem parte do contexto teórico.

O CSV contém horário com fuso, serviço, origem, destino, identificador de conta e resultado. Todos os identificadores são fictícios. O projeto não coleta dados do formulário de login, senhas ou tokens.

O script organiza os registros em janelas fixas de cinco minutos, em UTC, por serviço, origem e destino. Ele sinaliza três padrões didáticos.

1. Três ou mais falhas na mesma conta.
2. Falhas em três ou mais contas distintas no mesmo grupo.
3. Sucesso posterior à terceira falha na mesma conta, origem, destino e janela.

Os valores foram escolhidos para a amostra. Em uma implantação real, a equipe precisa calibrar a regra com o volume normal do serviço, acompanhar o efeito de NAT e proxies e testar janelas que se sobrepõem. Uma janela fixa pode dividir eventos próximos em dois intervalos. As regras podem sinalizar padrões simultâneos e dependem da qualidade da coleta.

## Resultados da execução local

| Cenário | Observação no CSV | Interpretação |
| --- | --- | --- |
| FTP | 3 falhas na mesma conta, da mesma origem, sem sucesso correlacionado na janela | Padrão compatível com tentativa repetida. Uma integração antiga com senha desatualizada também explicaria as falhas. |
| Web | 3 falhas e, depois, 1 sucesso na mesma conta, origem e janela | Prioridade de triagem. Verificar se o titular reconhece o horário, a origem e a sessão antes de classificar o evento. |
| SMB | 4 falhas em 3 contas a partir de uma origem | Padrão compatível com tentativa distribuída. O sucesso vindo de outra origem ficou fora da correlação. |
| Controle de comparação | 1 falha e 1 sucesso em outra conta web | Nenhum sinal pela regra didática. A sequência ilustra um erro de digitação seguido de autenticação normal. |

## Onde investigar e como reduzir o risco

| Serviço | Evidências para validar o achado | Controles prioritários |
| --- | --- | --- |
| FTP | Logs do daemon de FTP ou do sistema com data, origem, conta e resultado. Se houver autenticação aceita, correlacionar a sessão com os registros de transferência disponíveis. | Restringir a exposição do serviço e substituir FTP sem criptografia por SFTP quando compatível. Rever contas de serviço e o acesso a diretórios. |
| Web | Logs da aplicação ou do provedor de identidade, com resultado da autenticação e identificador de sessão ou de requisição. Cruzar com o proxy reverso quando necessário. | Adotar MFA, limitar tentativas de forma progressiva e padronizar respostas de falha. Avaliar se bloqueios podem ser usados para interromper o acesso de usuários legítimos. |
| SMB | Em Windows, consultar **Security** para os eventos **4625** (falha) e **4624** (sucesso), conforme a auditoria ativa. O tipo **3** indica logon de rede. Para atribuir o evento ao SMB e verificar o recurso, correlacionar com auditoria de compartilhamento ou outra fonte disponível. Em Samba, verificar os logs de autenticação configurados no servidor. | Bloquear acesso SMB da internet, segmentar a rede, revisar permissões de compartilhamento e retirar o SMBv1 após avaliar dependências legadas. |

Em uma investigação real, preservar os registros com o fuso e a janela da coleta, confirmar a cobertura dos logs e validar a origem e o resultado com o responsável pelo serviço. Um sucesso registrado indica que a autenticação foi aceita. Determinar se houve acesso indevido ou uso de um recurso exige outras evidências, como atividade da sessão ou auditoria de acesso ao arquivo. Falhas isoladas e lacunas de retenção devem aparecer na conclusão.

## Como reproduzir

Na raiz do projeto, com Python 3.10 ou superior:

```bash
python3 analisar_eventos.py eventos-sinteticos.csv
```

Saída obtida:

```text
Eventos analisados: 14
2026-12-10 13:00 UTC | FTP | origem-a → arquivos-lab | Falhas repetidas em conta-ftp-01: 3
2026-12-10 13:05 UTC | WEB | origem-b → portal-lab | Falhas repetidas em conta-web-01: 3
2026-12-10 13:05 UTC | WEB | origem-b → portal-lab | Sucesso após falhas em conta-web-01 às 13:08:05 UTC
2026-12-10 13:10 UTC | SMB | origem-c → compartilhamento-lab | Falhas distribuídas: 4 falhas em 3 contas
```

- [analisar_eventos.py](analisar_eventos.py) lê o CSV e gera os sinais de triagem usando a biblioteca padrão do Python.
- [eventos-sinteticos.csv](eventos-sinteticos.csv) contém os 14 eventos fictícios utilizados na execução.

## Aprendizado

A diferença mais útil para a triagem apareceu na distribuição das falhas. No FTP, várias falhas se concentraram em uma conta. No SMB, o sinal veio da quantidade de contas distintas. No cenário web, um sucesso após falhas elevou a prioridade da investigação e trouxe uma pergunta que o CSV, sozinho, não responde: quem realizou o acesso?

## Referências

- [DIO — Bootcamp AWS: Cibersegurança](https://www.dio.me/bootcamp/aws-ciberseguranca)
- [MITRE ATT&CK — Password Spraying](https://attack.mitre.org/techniques/T1110/003/)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [RFC 2577 — FTP Security Considerations](https://www.rfc-editor.org/rfc/rfc2577.html)
- [OpenSSH — Manual Pages](https://www.openssh.org/manual.html)
- [Microsoft Learn — Auditoria de logon no Windows](https://learn.microsoft.com/windows/security/threat-protection/auditing/audit-logon)
- [Microsoft Learn — Proteger o tráfego SMB](https://learn.microsoft.com/pt-br/windows-server/storage/file-server/smb-secure-traffic)
- [Microsoft Learn — Gerenciar versões do SMB](https://learn.microsoft.com/pt-br/windows-server/storage/file-server/troubleshoot/detect-enable-and-disable-smbv1-v2-v3)
