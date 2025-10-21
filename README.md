
# AISys Ingestor API

![Logo do Projeto](https://raw.githubusercontent.com/Lucasdfg07/Op_CDO_Plataform/main/public/icons/favicon-96x96.png)

Um microsserviço escalável, modular e pronto para produção para pré-processamento avançado de texto, detecção e enriquecimento de artefatos de engenharia de software utilizando LLMs (como GPT e Gemini). Projetado para integração com diversas plataformas e interação em tempo real através de uma interface Streamlit.

---

## Visão Geral da Arquitetura

O Ingestor API é construído sobre uma arquitetura de microsserviços orientada a eventos, garantindo escalabilidade e resiliência. Os componentes principais são:

-   **API (FastAPI):** Um servidor web assíncrono que atua como ponto de entrada. Ele valida as requisições, as registra no banco de dados e dispara tarefas em background para processamento.
-   **Worker (Celery):** Um ou mais processos que consomem tarefas de uma fila (RabbitMQ). Eles executam as operações pesadas, como a comunicação com LLMs, processamento de texto e atualizações no banco de dados, sem bloquear a API principal.
-   **Broker de Mensagens (RabbitMQ):** Gerencia as filas de tarefas, garantindo que as solicitações de processamento sejam entregues aos workers de forma confiável.
-   **Banco de Dados (PostgreSQL):** Armazena todas as informações, incluindo requisições, chunks de documentos, artefatos gerados (Épicos, Features, Histórias de Usuário, Tarefas) e logs de eventos.
-   **Cache (Redis):** Utilizado para cache de dados e gerenciamento de limites de requisição (rate limiting), melhorando a performance e a segurança.
-   **Interface de Testes (Streamlit):** Um painel interativo para acionar, monitorar e visualizar os resultados do processamento em tempo real.

## Tecnologias Utilizadas

-   **Python 3.11+**
-   **FastAPI:** Para a construção da API REST.
-   **Celery:** Para processamento de tarefas assíncronas.
-   **RabbitMQ:** Como broker de mensagens.
-   **PostgreSQL:** Como banco de dados relacional.
-   **SQLAlchemy:** Como ORM para interação com o banco de dados.
-   **Streamlit:** Para a interface de visualização e testes.
-   **Pydantic:** Para validação de dados e configurações.
-   **Docker & Docker Compose:** Para containerização e orquestração dos serviços.
-   **OpenAI & Google Gemini:** Como provedores de LLM.
-   **Tiktoken & Llama-Index:** Para tokenização e chunking de texto.

## Fluxo de Processamento de Documentos

O fluxo principal para transformar um documento de texto em artefatos estruturados (WBS) é dividido em fases assíncronas:

1.  **Requisição (`/preprocess`):**
    -   Um cliente (como a UI do Streamlit) envia um texto bruto para a API.
    -   A API cria um registro de `Request` no banco de dados com o status `PENDING`.
    -   Uma tarefa de "detecção de épicos" é enviada para a fila do Celery.

2.  **Fase 1: Detecção de Épicos (Worker):**
    -   O worker consome a tarefa de detecção.
    -   O texto é dividido em `chunks` (pedaços menores e gerenciáveis).
    -   Cada `chunk` é enviado para o LLM com um prompt para identificar e extrair "Épicos" potenciais.
    -   Os épicos detectados são armazenados temporariamente.

3.  **Fase 2: Enriquecimento de Épicos (Worker):**
    -   Após a detecção, uma tarefa de "enriquecimento" é disparada.
    -   Os épicos detectados são enviados novamente ao LLM, um a um, com um prompt específico para refinar, detalhar e adicionar informações de valor (como descrição, critérios de aceite, etc.).
    -   Os épicos enriquecidos são salvos como a primeira versão oficial na tabela `epics`.

4.  **Fase 3: Orquestração e Geração de Filhos (`/generate`):**
    -   A partir de um artefato "pai" (ex: um Épico), o cliente pode solicitar a geração de artefatos "filhos" (ex: Features).
    -   A API recebe a requisição, identifica o artefato pai e o tipo de filho a ser gerado.
    -   Uma tarefa de "geração" é enviada ao Celery.
    -   O worker constrói um contexto rico (usando o pai, chunks relevantes, etc.) e envia ao LLM com um prompt para gerar os filhos.
    -   O processo pode ser repetido hierarquicamente (Épico -> Features -> User Stories -> Tasks).

5.  **Fase 4: Desduplicação (`/deduplicate`):**
    -   Um endpoint especializado pode ser acionado para analisar um conjunto de artefatos do mesmo tipo.
    -   Utiliza o LLM para identificar semanticamente artefatos duplicados ou sobrepostos, sugerindo fusões.

---

## Como Executar o Projeto

### Pré-requisitos

-   Docker
-   Docker Compose
-   Git

### 1. Clonar o Repositório

```bash
git clone <URL-do-repositorio>
cd ingestor
```

### 2. Configuração do Ambiente

-   Crie uma cópia do arquivo `.env.example` e renomeie para `.env`.
-   Preencha **todas** as variáveis de ambiente no arquivo `.env`. Elas são essenciais para a comunicação entre os serviços, conexão com o banco de dados e chaves de API para os LLMs.

**Variáveis de Ambiente Essenciais (`.env`):**
```dotenv
# Banco de Dados PostgreSQL
DATABASE_URL=postgresql://user:password@postgres:5432/mydatabase

# RabbitMQ
RABBITMQ_HOST=rabbitmq
RABBITMQ_USER=user
RABBITMQ_PASSWORD=password
RABBITMQ_PREPROCESS_TRIGGER_QUEUE=preprocess_trigger_queue
RABBITMQ_PREPROCESS_NOTIFICATION_QUEUE=preprocess_notification_queue
RABBITMQ_GENERATION_STATUS_QUEUE=generation_status_queue

# Celery
CELERY_BROKER_URL=amqp://user:password@rabbitmq:5672/
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Redis Cache
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# LLMs - Adicione suas chaves
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...

# Outras configurações da aplicação...
```

### 3. Build e Execução com Docker Compose

Com o Docker em execução, suba todos os serviços:

```bash
docker-compose up --build -d
```

O comando `-d` executa os contêineres em modo "detached" (em background).

### 4. Acessando os Serviços

-   **Documentação da API (Swagger):** [http://localhost:8001/docs](http://localhost:8001/docs)
-   **Interface de Testes (Streamlit):** [http://localhost:8501](http://localhost:8501)
-   **Monitoramento do RabbitMQ:** [http://localhost:15672](http://localhost:15672) (login com as credenciais do `.env`)

### 5. Monitorando os Logs

Para visualizar os logs de todos os serviços em tempo real:
```bash
docker-compose logs -f
```

Para visualizar os logs de um serviço específico (ex: o worker):
```bash
docker-compose logs -f preprocess_worker
```

---

## Documentação da API

A API é o ponto central para interagir com o sistema.

### Rota: `/api/v1/trigger`

#### `POST /preprocess`
-   **Descrição:** Dispara o fluxo completo de pré-processamento (detecção e enriquecimento de épicos) a partir de um texto.
-   **Payload:** `PreprocessTriggerRequest`
-   **Resposta:** `PreprocessTriggerResponse` com o `request_id` para acompanhamento.

#### `POST /orchestrate`
-   **Descrição:** Dispara a geração de artefatos filhos a partir de um conjunto de artefatos pais.
-   **Payload:** `OrchestrationTriggerRequest`
-   **Resposta:** `OrchestrationTriggerResponse` com o `request_id`.

#### `POST /deduplicate`
-   **Descrição:** Inicia uma tarefa de desduplicação para um conjunto de artefatos.
-   **Payload:** `DeduplicationRequest`
-   **Resposta:** `DeduplicationResponse` com o `task_id` da tarefa Celery.

#### `GET /status/{request_id}`
-   **Descrição:** Consulta o status de uma requisição de processamento.
-   **Resposta:** `JobStatusResponse` com o status atual e detalhes da requisição.

### Rota: `/api/v1/generate`

#### `POST /generate`
-   **Descrição:** Rota principal para a geração de qualquer tipo de artefato a partir de um pai. Utilizada intensivamente pela UI para a construção da WBS.
-   **Payload:** `GenerationRequest`
-   **Resposta:** `GenerationResponse` com o `request_id` da tarefa.

#### `POST /reprocess/{artifact_type}/{artifact_id}`
-   **Descrição:** Permite reprocessar um artefato existente, aplicando correções ou melhorias com base em novo input do usuário.
-   **Payload:** `ReprocessRequest`
-   **Resposta:** `GenerationResponse` com o `request_id`.

#### `POST /independent`
-   **Descrição:** Permite a criação de um artefato de forma "independente", sem necessariamente um pai direto, mas dentro de um projeto.
-   **Payload:** `IndependentCreationRequest`
-   **Resposta:** `GenerationResponse` com o `request_id`.

### Rota: `/api/v1/estimate`

#### `POST /estimate`
-   **Descrição:** Fornece uma estimativa de custo, tokens e chunks para o processamento de um texto, antes de iniciar o fluxo completo.
-   **Payload:** `EstimateRequest`
-   **Resposta:** `EstimateResponse` com os detalhes da estimativa.

### Rota: `/api/v1/health`

#### `GET /health`
-   **Descrição:** Realiza um health check completo e detalhado de todos os serviços (Banco de Dados, Redis, RabbitMQ, Celery, LLMs), retornando o status de cada um.
-   **Resposta:** `HealthResponse`.

---

## Interface de Testes (Streamlit)

A aplicação em Streamlit (`http://localhost:8501`) oferece uma interface rica para:
-   **Iniciar Novos Projetos:** Submeter um texto para detecção de épicos.
-   **Carregar Projetos Existentes:** Visualizar a WBS de um projeto já processado através do seu `Team Project ID`.
-   **Visualização Hierárquica (WBS):** Navegar pelos artefatos em uma estrutura de árvore (drill-down/drill-up).
-   **Geração Interativa:** Clicar em um botão para gerar artefatos filhos (ex: gerar *User Stories* a partir de uma *Feature*).
-   **Monitoramento:** Acompanhar o status das requisições.

---

## 🚀 Deploy na Nuvem

### Configuração para Produção

O projeto agora está configurado para ser executado completamente na nuvem com todos os serviços incluídos no Docker Compose:

#### **Serviços Incluídos:**
- ✅ **PostgreSQL 15** - Banco de dados principal
- ✅ **Redis 7** - Cache e backend do Celery
- ✅ **RabbitMQ 3** - Message broker com interface de gerenciamento
- ✅ **API FastAPI** - Servidor principal
- ✅ **Celery Worker** - Processamento assíncrono
- ✅ **Streamlit UI** - Interface de testes

#### **Recursos de Produção:**
- 🔄 **Health Checks** - Verificação automática de saúde dos serviços
- 📊 **Volumes Persistentes** - Dados do PostgreSQL são mantidos
- 🔒 **Variáveis de Ambiente** - Configuração segura via `.env`
- 🚀 **Inicialização Automática** - Tabelas criadas automaticamente no primeiro boot
- ⚡ **Dependências Inteligentes** - Serviços aguardam dependências estarem prontas

#### **Comandos para Deploy:**

```bash
# 1. Clone o repositório
git clone <URL-do-repositorio>
cd ingestor

# 2. Configure as variáveis de ambiente
cp ENV_VARIABLES.md .env
# Edite o .env com suas chaves de API

# 3. Execute o deploy
docker-compose up --build -d

# 4. Verifique o status
docker-compose ps

# 5. Monitore os logs
docker-compose logs -f
```

#### **Acessos Após Deploy:**
- **API Documentation:** `http://seu-servidor:8001/docs`
- **Streamlit UI:** `http://seu-servidor:8501`
- **RabbitMQ Management:** `http://seu-servidor:15672`
- **Health Check:** `http://seu-servidor:8001/api/v1/health`

---

## 📊 Migração para Schema Isolado

Para deploy em produção sem interferir com o banco atual, foi criado um schema isolado `ingestor_api`:

### **Migração Automática:**

```bash
# Executar migração completa
python scripts/complete_migration.py
```

### **Migração Manual:**

```bash
# 1. Criar schema e tabelas
python scripts/execute_schema_sql.py

# 2. Exportar prompts ativos
python scripts/export_active_prompts.py

# 3. Inserir prompts no novo schema
python scripts/insert_prompts_to_schema.py

# 4. Configurar aplicação
python scripts/configure_app_for_schema.py
```

### **Estrutura do Novo Schema:**

O schema `ingestor_api` contém todas as tabelas necessárias:

- **prompt_templates** - Templates de prompts para LLMs
- **requests** - Requisições de processamento
- **document_chunks** - Chunks de documentos
- **epics** - Épicos detectados e enriquecidos
- **features** - Features geradas a partir de épicos
- **user_stories** - Histórias de usuário
- **tasks** - Tarefas técnicas
- **bugs, issues, pbis** - Outros artefatos
- **test_cases, actions** - Casos de teste
- **wbs** - Estrutura de breakdown
- **processing_events** - Logs de eventos
- **artifact_chunks** - Associações artefato-chunk
- **epic_consolidation_temp** - Tabela temporária para consolidação

### **Configuração para Produção:**

```bash
# Opção 1: Modificar DATABASE_URL
DATABASE_URL=postgresql://user:password@host:port/database?options=-csearch_path=ingestor_api,public

# Opção 2: Definir schema padrão
ALTER DATABASE your_database_name SET search_path TO ingestor_api, public;
```

### **Verificação:**

```sql
-- Verificar schema atual
SELECT current_schema();

-- Verificar tabelas
SELECT table_name FROM information_schema.tables WHERE table_schema = 'ingestor_api';

-- Verificar prompts
SELECT COUNT(*) FROM ingestor_api.prompt_templates WHERE is_active = true;
```
