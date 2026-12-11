# Relatório de apresentação — Rover AgroTech

## 1. Nome e objetivo

**Rover AgroTech** é um sistema de monitoramento agrícola. Seu objetivo é reunir informações de rovers, como leituras de sensores e localização, para consulta em um painel web.

## 2. Problema que busca resolver

O projeto busca facilitar o acompanhamento das condições do campo e das informações enviadas pelos rovers. Em vez de consultar cada dado separadamente, a equipe pode visualizar as informações organizadas em um único sistema.

## 3. Como funciona

O sistema foi preparado para receber mensagens de telemetria por MQTT. Um serviço recebe e valida essas mensagens, registra os dados no banco e os disponibiliza por uma API. O painel web consulta a API e apresenta os dados em telas de visão geral, histórico e localização.

## 4. Principais funcionalidades

- Cadastro, consulta e gerenciamento de rovers.
- Organização de acesso por usuários e equipes.
- Recebimento e armazenamento de telemetrias, incluindo dados de sensores, bateria e coordenadas.
- Painel com gráficos e indicadores de monitoramento.
- Consulta do histórico, com filtros e seleção de rover.
- Exibição da localização em mapa quando há coordenadas disponíveis.
- Modo de demonstração visual, que explica as telas sem apresentar leituras fictícias.

## 5. Tecnologias e ferramentas

- **Python, Django e Django REST Framework:** estrutura do servidor e API.
- **MySQL:** banco de dados configurado para a aplicação.
- **JWT:** autenticação das chamadas à API.
- **MQTT e Paho MQTT:** comunicação prevista para receber telemetrias.
- **HTML, CSS e JavaScript:** construção do painel web.
- **Chart.js e Leaflet/OpenStreetMap:** gráficos e mapas.

## 6. Estrutura geral do sistema

- `setup/`: configurações e endereços da aplicação.
- `api_rover/`: dados de rovers e telemetrias, regras de acesso e API.
- `dashboard/`: páginas, estilos e scripts do painel web.
- `mqtt_worker.py`: serviço que recebe mensagens MQTT e as grava no sistema.
- `manage.py` e `requirements.txt`: comandos de administração e dependências do projeto.

## 7. O que já foi desenvolvido

O código inclui a API, autenticação, controle de acesso por equipe, cadastro e consulta de rovers, armazenamento de telemetrias e telas web para visualização. Também existe um serviço MQTT com validação dos dados recebidos e suporte a mensagens de teste ou simulação.

Os testes automatizados do Django foram executados: **30 testes passaram**, cobrindo, entre outros pontos, autenticação, permissões, API e processamento de mensagens MQTT.

## 8. O que ainda precisa ser desenvolvido ou melhorado

- Integrar e validar o fluxo completo com rover, sensores e comunicação física. Não foi localizado firmware de ESP32 no projeto analisado.
- Confirmar o funcionamento com um broker MQTT e equipamentos reais; os testes de software, por si só, não comprovam essa integração.
- Preparar as configurações de segurança e operação para implantação fora do ambiente de desenvolvimento.
- Não foi localizado aplicativo móvel na versão do projeto analisada; a interface presente é o painel web.

## 9. Resultados alcançados

Foi construída uma base funcional de software para administrar rovers, receber e consultar dados e apresentá-los em um painel. A aprovação dos testes automatizados demonstra que os principais fluxos cobertos por eles funcionam no ambiente de teste. Há também recursos de simulação, que devem ser diferenciados de medições reais.

## 10. Conclusão

O Rover AgroTech já possui os componentes principais de uma plataforma web de monitoramento agrícola: API, banco de dados, recepção de telemetria e painel de visualização. O projeto está em estágio de protótipo de software; para comprovar o monitoramento em campo, ainda é necessário integrar e validar o sistema com os equipamentos e dados reais.
