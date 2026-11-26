# Auditoria Tecnica Completa - Rover AgroTech

## 1. Resumo executivo

O Rover AgroTech possui uma base funcional em tres frentes:

- Backend Django/Django REST Framework com modelos, autenticacao JWT, controle por equipes e integracao MQTT.
- Dashboard web em HTML, CSS e JavaScript com telemetrias, graficos, historico e localizacao.
- Aplicativo Flutter para Android, iOS, web e desktop, ainda parcialmente separado da API.

Diferencas importantes foram identificadas entre codigo implementado, integracao funcional e funcionalidade validada:

- JWT, modelos, endpoints de rovers e telemetrias estao implementados no backend.
- Controle por `is_staff` e por equipes esta implementado e coberto por testes Django.
- O worker MQTT esta implementado e realiza validacao e persistencia de telemetrias.
- Nao foi identificado firmware ESP32 no repositorio.
- Nao ha evidencias de integracao fisica ponta a ponta entre sensores, LoRa e broker.
- O login exibido em `tccmobile/agrotech_mobile/lib/pages/login/login_page.dart` nao utiliza o JWT implementado no backend.
- Algumas telas mobile usam armazenamento local e simulacoes, sem integracao com o Django.
- Existe uma suite Django de testes, mas o modulo MQTT possui incompatibilidades internas que podem impedir sua execucao.

O estado geral encontrado e de prototipo avancado, mas nao de sistema plenamente validado em producao.

## 2. Visao geral da arquitetura

```text
ESP32/sensores/LoRa
        |
        | MQTT - firmware nao identificado
        v
Broker MQTT CloudAMQP
        |
        v
mqtt_worker.py
        |
        v
Django ORM -> MySQL
        |
        v
DRF API REST + JWT
        |
        +--> Dashboard web HTML/JS
        |
        +--> Aplicativo Flutter
```

### Tecnologias principais

- Python
- Django 5.2
- Django REST Framework 3.16.1
- Simple JWT 5.5.1
- MySQL via mysqlclient
- Paho MQTT 2.1.0
- drf-yasg
- django-cors-headers
- Flutter/Dart
- JavaScript vanilla
- Chart.js
- Leaflet 1.9.4
- OpenStreetMap
- SQLite em memoria para testes

## 3. Estrutura de diretorios

### Backend

- `manage.py`: entrada administrativa do Django.
- `setup/`: configuracoes globais.
- `setup/settings.py`: aplicacoes, banco, JWT, CORS, middleware e seguranca.
- `setup/urls.py`: endpoints REST, Swagger, Redoc e admin.
- `setup/test_settings.py`: banco SQLite isolado para testes.
- `setup/integration_settings.py`: configuracao segura para testes de integracao.
- `api_rover/`: aplicacao principal.
- `api_rover/models.py`: entidades `Rover` e `Telemetria`.
- `api_rover/api/serializers.py`: serializadores REST.
- `api_rover/api/viewsets.py`: regras de acesso e endpoints.
- `api_rover/migrations/`: historico das tabelas.

### Integracao MQTT

- `mqtt_worker.py`: worker principal que recebe, valida e persiste telemetrias.
- `receber_telemetria.py`: monitor MQTT somente para leitura.
- `teste_mqtt.py`: publicador de telemetria simulada.
- `api_rover/test_mqtt_worker.py`: testes unitarios e de integracao MQTT.

### Dashboard web

- `dashboard/index.html`: visao geral.
- `dashboard/rovers.html`: listagem e cadastro de rovers.
- `dashboard/historico.html`: historico.
- `dashboard/localizacao.html`: mapa e localizacao.
- `dashboard/login.html`: autenticacao web.
- `dashboard/js/`: chamadas HTTP, grafico, filtros e navegacao.
- `dashboard/css/`: estilos.

### Aplicativo Flutter

- `tccmobile/agrotech_mobile/lib/main.dart`: inicializacao e tema.
- `tccmobile/agrotech_mobile/lib/pages/`: login, administrador, cliente, rovers, telemetria e configuracoes.
- `tccmobile/agrotech_mobile/lib/services/`: API, autenticacao e armazenamento local.
- `tccmobile/agrotech_mobile/lib/models/`: modelos locais Rover, Telemetria e UserRole.
- O projeto possui scaffolding Android, iOS, macOS, Linux, Windows e Web.

## 4. Analise do backend

### Aplicativo Django

Existe uma unica aplicacao de dominio: `api_rover`.

Aplicacoes Django auxiliares:

- `django.contrib.admin`
- `django.contrib.auth`
- `django.contrib.contenttypes`
- `django.contrib.sessions`
- `django.contrib.messages`
- `django.contrib.staticfiles`

### Modelos

#### Rover

Definido em `api_rover/models.py`.

- `id_rover`: `CharField`, maximo 50 caracteres, chave primaria.
- `nome`: `CharField`, maximo 100 caracteres, obrigatorio.
- `bateria`: `FloatField`, valor padrao `100.0`.
- `ultima_conexao`: `DateTimeField`, atualizacao automatica.
- `equipe`: `ForeignKey` opcional para `django.contrib.auth.models.Group`.

Relacionamentos:

- Um rover pertence a no maximo uma equipe.
- Uma equipe pode possuir muitos rovers.
- `on_delete=PROTECT` impede remover uma equipe com rovers associados.

#### Telemetria

- Chave primaria automatica `BigAutoField`.
- `rover`: chave estrangeira obrigatoria para `Rover`.
- `on_delete=CASCADE`, removendo telemetrias junto com o rover.
- `umidade_solo`, `umidade_ar`, `temperatura_ar`, `qualidade_ar`: opcionais.
- `latitude`: decimal com 10 digitos totais e 8 decimais.
- `longitude`: decimal com 11 digitos totais e 8 decimais.
- `sinal_lora_rssi`: inteiro opcional.
- `data_hora`: gerada automaticamente na criacao.

### Serializers

- `RoverSerializer`: expõe todos os campos e exige a chave da equipe.
- `EquipeSerializer`: expõe `id` e `name`.
- `TelemetriaSerializer`: expõe todos os campos.

O serializer nao possui validacoes de faixa para coordenadas, umidade, temperatura, bateria ou RSSI.

### ViewSets

#### RoverViewSet

- `queryset = Rover.objects.all()`
- `ModelViewSet`
- Usuarios staff veem todos os rovers.
- Usuarios comuns veem apenas rovers das equipes associadas ao usuario.
- Metodos seguros sao permitidos a usuarios autenticados.
- Criacao, atualizacao e exclusao exigem `is_staff`.

#### EquipeViewSet

- `ReadOnlyModelViewSet`.
- Somente usuarios staff podem acessar.
- Lista grupos por nome.

#### TelemetriaViewSet

- `ReadOnlyModelViewSet`.
- Exige autenticacao.
- Usuarios comuns veem somente telemetrias de rovers das suas equipes.
- Usuarios staff veem todas as telemetrias.
- Suporta filtro `rover=<id_rover>`.

### Endpoints

- `GET/POST/PUT/PATCH/DELETE /rovers/`
- `GET/PUT/PATCH/DELETE /rovers/<id>/`
- `GET /equipes/`
- `GET /telemetrias/`
- `GET /telemetrias/<id>/`
- `POST /api/token/`
- `POST /api/token/refresh/`
- `GET /swagger/`
- `GET /redoc/`
- `GET /admin/`

### Fluxo da telemetria MQTT

1. O worker recebe o payload.
2. Converte bytes para UTF-8.
3. Executa `json.loads`.
4. Rejeita JSON nao objeto e campos desconhecidos.
5. Aceita `id_rover` ou `rover_id`.
6. Aceita `umidade` como alias de `umidade_solo`.
7. Busca o rover pelo identificador.
8. Cria e valida `TelemetriaSerializer`.
9. Persiste em transacao atomica.
10. Atualiza `ultima_conexao` do rover.

## 5. Banco de dados

### Banco principal

- MySQL
- Host padrao: `localhost`
- Porta padrao: `3306`
- Banco padrao: `TCC`
- Usuario padrao: `root`
- Charset: `utf8mb4`

Existe uma senha de banco fixa no codigo: `Senai901`.

### Banco de testes

`setup/test_settings.py` usa SQLite em memoria.

### Migacoes

- `0001_initial.py`: cria `Rover` e `Telemetria`.
- `0002_rover_equipe.py`: adiciona o relacionamento entre rover e grupo.

Nao existe migracao Django para talhoes.

### Relacionamentos

- `Rover` para `Telemetria`: um para muitos.
- `Rover` para `Group`: muitos para um.
- `User` para `Group`: muitos para muitos por Django auth.

## 6. Hardware e comunicacao

### ESP32

Nao foi identificado:

- firmware `.ino`;
- projeto Arduino/PlatformIO;
- configuracao de Wi-Fi;
- publicacao MQTT;
- integracao LoRa;
- implementacao dos sensores;
- reconexao ou atualizacao remota.

### MQTT

Configuracao encontrada no worker:

- Broker padrao: `jaragua.lmq.cloudamqp.com`
- Porta padrao: `8883`
- TLS ativado na porta `8883`
- Usuario e senha obrigatorios
- Topico padrao: `agrotech/rover/+/telemetria`
- Paho MQTT 3.1.1
- QoS da assinatura: `0`

Scripts auxiliares:

- `receber_telemetria.py`: assina telemetria e status.
- `teste_mqtt.py`: publica em `agrotech/rover/ROVER-01/telemetria`.

### Payload suportado

Campos aceitos pelo worker:

- `id_rover` ou `rover_id`
- `umidade_solo`
- `umidade`
- `umidade_ar`
- `temperatura_ar`
- `qualidade_ar`
- `latitude`
- `longitude`
- `sinal_lora_rssi`
- `estado_solo`
- `chuva`
- `leitura_chuva`

Entretanto, `estado_solo`, `chuva` e `leitura_chuva` sao apenas validados e nao persistidos.

### LoRa

Ha apenas o campo `sinal_lora_rssi` no modelo e na API. Nao foi identificado gateway, firmware LoRa ou conversao LoRa/MQTT.

## 7. Analise do frontend

Nao existe React no projeto.

### Dashboard web

Responsavel por:

- login JWT;
- listagem de rovers;
- cadastro e exclusao de rovers;
- consulta de telemetria;
- graficos;
- historico;
- mapa;
- atualizacao a cada cinco segundos;
- logout.

Endpoints consumidos:

- `GET /rovers/`
- `POST /rovers/`
- `DELETE /rovers/<id>/`
- `GET /telemetrias/?rover=<id>`
- `POST /api/token/`

Os tokens sao armazenados em `localStorage`.

### Flutter

Responsavel por:

- navegacao e tema;
- telas de cliente e administrador;
- cadastro local de rovers e talhoes;
- modelo local de dados;
- chamadas REST;
- armazenamento com `SharedPreferences`.

Problemas encontrados:

- `ApiService.baseUrl` usa `127.0.0.1:8000`.
- `AuthService.baseUrl` usa `10.0.2.2:8000`.
- O login real em `AuthService.login` nao e chamado pela tela atual.
- A tela de login aceita credenciais simuladas.
- A configuracao administrativa fixa usa `admin@gmail.com` e `admin123`.

## 8. Autenticacao e permissoes

### Backend

- JWT via Simple JWT.
- Telemetrias exigem autenticacao.
- Equipes exigem usuario staff.
- Rovers permitem leitura autenticada.
- Escrita de rovers exige `is_staff`.

Usuarios comuns veem apenas rovers e telemetrias das equipes as quais pertencem.

Usuarios staff veem todos os rovers e telemetrias.

Nao ha controle por proprietario individual fora dos grupos Django.

### Problemas

- A sessao mobile pode existir sem access token.
- Tokens mobile sao armazenados em SharedPreferences sem criptografia.
- Nao existe rota real de cadastro de usuarios no backend usada pelo Flutter.
- Nao existe refresh automatico no Flutter.

## 9. Funcionalidades identificadas

| Funcionalidade | Estado | Evidencia |
|---|---|---|
| CRUD administrativo de rovers | Implementada no codigo | `RoverViewSet`, Django admin e dashboard |
| Listagem de equipes | Implementada no codigo | `EquipeViewSet` |
| Consulta de telemetria | Implementada no codigo | `TelemetriaViewSet` |
| Historico de telemetria | Implementada no dashboard | `historico.js` |
| Graficos de sensores | Implementada no dashboard | Chart.js em `dashboard.js` |
| Localizacao por GPS | Implementada no dashboard | Leaflet em `localizacao.js` |
| Login JWT web | Implementada no codigo | `login.js`, `TokenObtainPairView` |
| Login JWT Flutter | Implementado no service, nao ligado a tela atual | `AuthService.login` |
| Sessao mobile | Parcial/simulada | `AuthService.salvarLogin` |
| Controle por equipes | Implementado e testado | `RoverViewSet`, `TelemetriaViewSet`, testes |
| Worker MQTT | Implementado no codigo | `mqtt_worker.py` |
| Validacao MQTT | Implementada no codigo | `validate_payload` |
| Persistencia MQTT | Implementada no codigo | `process_payload` |
| Monitor MQTT | Implementado no codigo | `receber_telemetria.py` |
| Publicador MQTT de teste | Implementado no codigo | `teste_mqtt.py` |
| Cadastro de rover no Flutter | Apenas local | `CadastroRoverScreen`, `RoverStorage` |
| Cadastro de talhao no Flutter | Apenas simulado/local | `CadastroTalhaoScreen`, `TalhaoStorage` |
| Recuperacao de senha | Nao implementada | simulacao em `EsqueciSenhaScreen` |
| Login Google/Apple | Nao implementado | mensagens de desenvolvimento |
| Cadastro de conta | Nao implementado | mensagem de desenvolvimento |
| Integracao ESP32 | Nao identificada | nenhum firmware encontrado |
| Comunicacao LoRa fisica | Nao identificada | apenas campo RSSI |

## 10. Problemas e pontos de atencao

### Gravidade critica

1. Senha de banco fixa em codigo no arquivo `setup/settings.py`.
2. Credencial administrativa fixa `admin123` no login Flutter.
3. Modulo MQTT de testes nao compila ou nao importa corretamente:
   - importa `publisher_config`, inexistente em `teste_mqtt.py`;
   - chama `mqtt_config(environ)`, mas a funcao nao aceita argumento;
   - espera que a validacao nao persista `temperatura_ar=None`, enquanto o codigo normaliza esse campo.

### Gravidade alta

1. Login mobile nao autentica no Django.
2. `isLoggedIn` considera valida uma flag `logged_in` sem access token.
3. URLs da API mobile sao diferentes entre login e telemetria.
4. `ALLOWED_HOSTS` esta vazio.
5. `DEBUG` esta ativo por padrao.
6. Sem configuracao segura de `SECRET_KEY`.
7. Tokens armazenados em SharedPreferences sem criptografia.

### Gravidade media

1. Sem paginacao configurada para telemetrias.
2. Bateria nao possui atualizacao por MQTT.
3. Campos `estado_solo`, `chuva` e `leitura_chuva` sao perdidos no banco.
4. Coordenadas e sensores nao possuem validacao de faixa no serializer.
5. Publicador de teste usa `umidade=1200`, sem unidade clara.
6. Flutter salva refresh token, mas nao realiza renovacao.
7. Estrutura MQTT usa topicos diferentes em scripts antigos e novos.

### Organizacao

- Muitos comentarios extensos e baixa separacao de responsabilidades.
- HTML e JavaScript repetidos em varias paginas.
- `api_rover/views.py` esta vazio.
- `TesteApiPage` nao realiza uma verificacao real.
- README Flutter continua como template padrao.
- Existem `.venv`, `.dart_tool`, `build`, `__pycache__` e artefatos gerados no projeto.

## 11. Testes e qualidade

### Testes existentes

Arquivos encontrados:

- `api_rover/tests.py`
- `api_rover/test_mqtt_worker.py`

Cobertura implementada:

- obtencao e renovacao de JWT;
- acesso sem autenticacao;
- acesso por equipe;
- usuario staff versus usuario comum;
- criacao de rover;
- equipe obrigatoria;
- filtro de telemetria;
- isolamento entre equipes;
- CRUD de rover;
- telemetria somente leitura;
- persistencia MQTT;
- payload invalido;
- rover inexistente;
- configuracao MQTT.

### Limitacoes

- Nao foi identificado resultado registrado dos testes.
- Nao foi encontrado teste Flutter.
- Nao foi encontrado teste JavaScript.
- Nao foi encontrado teste ESP32/LoRa.
- Nao foi encontrado teste E2E ou navegador.

### Validacoes futuras necessarias

- carga do MySQL;
- reconexao MQTT;
- entrega duplicada;
- inatividade e timeout;
- range de sensores;
- coordenadas invalidas;
- concorrencia de telemetrias;
- expiração de JWT;
- CORS nas tres plataformas;
- comportamento em broker indisponivel.

## 12. Estagio atual do desenvolvimento

### Desenvolvido

- Estrutura Django.
- Modelos e migracoes.
- API REST com JWT.
- Permissoes por equipe e staff.
- Worker MQTT.
- Dashboard web.
- Graficos, historico e mapa.
- Aplicativo Flutter.
- Testes Django.

### Parcialmente desenvolvido

- Login mobile.
- Integracao mobile.
- Comunicacao MQTT.
- Cadastro mobile.
- Cadastro de talhoes.
- Atualizacao de bateria.
- Recuperacao de senha.
- Testes MQTT.

### Ainda nao identificado

- Firmware ESP32.
- LoRa fisico.
- Hardware validado.
- Modelo Django de talhao.
- Cadastro real de usuarios mobile.
- Recuperacao real de senha.
- Login Google/Apple.
- Configuracao segura de producao.

## 13. Pendencias

1. Reparar ou revisar a suite MQTT.
2. Definir formato oficial do JSON ESP32.
3. Adicionar firmware ESP32 ao repositorio.
4. Formalizar os sensores existentes.
5. Criar modelo/backend de talhao.
6. Conectar telas mobile ao Django.
7. Remover login simulado.
8. Remover senha administrativa fixa.
9. Remover senha padrao do banco.
10. Configurar secret, hosts, banco e CORS por ambiente.
11. Implementar refresh automatico.
12. Validar bateria, coordenadas e ranges.
13. Adicionar paginacao.
14. Validar broker em ambiente controlado.
15. Definir quais interfaces serao oficialmente mantidas.

## 14. Recomendacoes tecnicas

### Seguranca

- Externalizar todas as credenciais.
- Desativar DEBUG em producao.
- Configurar `ALLOWED_HOSTS`.
- Remover credenciais administrativas fixas.
- Usar armazenamento seguro para tokens mobile.
- Implementar refresh automatico.
- Restringir Swagger e admin em producao quando necessario.

### Backend

- Validar ranges dos campos.
- Criar modelo de talhao.
- Adicionar atualizar bateria por hardware/API.
- Adicionar paginacao.
- Padronizar respostas de erro.
- Adicionar logs estruturados.

### MQTT

- Definir um schema oficial.
- Definir versionamento do payload.
- Decidir como processar QoS e duplicidade.
- Persistir ou descartar formalmente campos extras.
- Implementar reconexao e recuperacao.
- Separar broker local, teste e producao.

### Frontends

- Unificar URLs da API por ambiente.
- Fazer o Flutter usar login JWT real.
- Remover dados simulados de autenticação.
- Implementar logout apos falha de refresh.
- Indicar claramente dados simulados ou reais.

### Qualidade

- Corrigir os testes atuais antes de ampliar cobertura.
- Separar testes unitarios, integracao API e integracao MQTT.
- Adicionar testes Flutter e JavaScript.
- Adicionar CI e lint.
- Remover artefatos compilados do repositorio.

## 15. Plano sugerido para as proximas etapas

1. Preparar ambiente seguro e documentar variaveis obrigatorias.
2. Reparar a suite Django/MQTT.
3. Validar migracoes e MySQL.
4. Definir payload oficial MQTT.
5. Implementar ou integrar firmware ESP32.
6. Validar uma telemetria fisica ponta a ponta.
7. Remover login administrativo/simulado do Flutter.
8. Integrar login Flutter ao JWT.
9. Implementar talhao no backend e nas interfaces.
10. Validar equipes e permissoes com usuarios reais.
11. Executar teste completo: ESP32 -> LoRa/MQTT -> Django -> banco -> dashboard/mobile.
12. Somente entao considerar implantacao em producao.
