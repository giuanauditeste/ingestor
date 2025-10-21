# API Documentation - Preprocessing Service

## Visão Geral

O Preprocessing Service é responsável por processar textos longos e detectar épicos iniciais, além de orquestrar a geração hierárquica de artefatos. O serviço oferece três fases principais:

1. **Fase 0**: Estimativa de custos e recursos
2. **Fase 1**: Detecção de épicos
3. **Fase 2**: Enriquecimento de épicos
4. **Fase 3**: Orquestração hierárquica (NOVA)

## Autenticação

Todos os endpoints protegidos requerem autenticação JWT. Inclua o token no header:

```
Authorization: Bearer <your-jwt-token>
```

## Endpoints

### 1. Estimação e Processamento

#### POST /api/v1/estimate

Estima o custo e recursos necessários para processar um texto.

**Request Body:**
```json
{
  "text": "Texto completo para processamento",
  "project_id": 123,
  "chunk_size": 600,
  "chunk_overlap": 150
}
```

**Response:**
```json
{
  "chars": 15000,
  "words": 2500,
  "estimated_input_tokens": 3750,
  "estimated_chunks": 25,
  "estimated_llm_cost": 0.075,
  "cost_currency": "USD"
}
```

### 2. Trigger e Orquestração

#### POST /api/v1/preprocess

Dispara o pipeline completo de pré-processamento (detecção + enriquecimento).

**Request Body:**
```json
{
  "team_project_id": 123,
  "project_uuid": "uuid-do-projeto",
  "text": "Texto completo para processamento",
  "language": "português",
  "perform_anonymization": true
}
```

**Response:**
```json
{
  "request_id": "uuid-da-requisição",
  "status": "triggered",
  "message": "Preprocessing pipeline initiated successfully"
}
```

#### POST /api/v1/orchestrate

Dispara a geração hierárquica de artefatos filhos a partir de artefatos pais.

**Request Body:**
```json
{
  "project_uuid": "uuid-do-projeto",
  "parent_artifact_type": "epic",
  "parent_artifact_ids": [1, 2, 3],
  "child_artifact_type_to_generate": "feature",
  "language": "português",
  "use_anonymization": true
}
```

**Response:**
```json
{
  "request_id": "uuid-da-requisição",
  "status": "triggered",
  "message": "Hierarchical artifact generation initiated successfully"
}
```

#### GET /api/v1/status/{request_id}

Consulta o status de uma requisição de processamento.

**Response:**
```json
{
  "request_id": "uuid-da-requisição",
  "status": "COMPLETED",
  "created_at": "2024-01-01T10:00:00Z",
  "updated_at": "2024-01-01T10:05:00Z",
  "error_message": null
}
```

#### POST /api/v1/trigger-via-queue

Dispara o processamento via fila RabbitMQ (alternativa ao trigger direto).

**Request Body:** (mesmo formato do `/preprocess`)

**Response:**
```json
{
  "request_id": "uuid-da-requisição",
  "status": "queued",
  "message": "Preprocessing request queued successfully"
}
```

### 3. Health Check e Monitoramento

#### GET /api/v1/health

Health check avançado que verifica todos os serviços.

**Response:**
```json
{
  "status": "healthy",
  "services": {
    "database": {
      "status": "healthy",
      "message": "Database connection successful"
    },
    "redis": {
      "status": "healthy",
      "message": "Redis connection successful"
    },
    "rabbitmq": {
      "status": "healthy",
      "message": "RabbitMQ connection successful"
    },
    "celery": {
      "status": "healthy",
      "message": "Celery workers active: 2"
    },
    "api_main": {
      "status": "healthy",
      "message": "Main API connection successful"
    },
    "openai": {
      "status": "healthy",
      "message": "OpenAI connection successful"
    },
    "gemini": {
      "status": "disabled",
      "message": "Gemini API key not configured"
    }
  },
  "timestamp": "2024-01-01T10:00:00Z"
}
```

#### GET /api/v1/health/cache

Estatísticas do cache.

**Response:**
```json
{
  "type": "redis",
  "total_keys": 150,
  "memory_usage": "2.5MB",
  "connected_clients": 3,
  "keyspace_hits": 1250,
  "keyspace_misses": 50
}
```

#### GET /api/v1/health/circuit-breakers

Estatísticas dos circuit breakers.

**Response:**
```json
{
  "api_main": {
    "name": "api_main",
    "state": "CLOSED",
    "failure_count": 0,
    "success_count": 15,
    "total_calls": 15,
    "total_failures": 0,
    "total_successes": 15,
    "failure_threshold": 5,
    "recovery_timeout": 60
  }
}
```

#### POST /api/v1/health/circuit-breakers/reset

Reseta todos os circuit breakers.

**Response:**
```json
{
  "message": "Circuit breakers reset successfully"
}
```

#### GET /api/v1/health/simple

Health check simples para load balancers.

**Response:**
```json
{
  "status": "ok",
  "timestamp": "2024-01-01T10:00:00Z"
}
```

### 4. Endpoints Internos

#### GET /internal/epics

Busca detalhes de épicos por IDs (comunicação entre serviços).

**Query Parameters:**
- `epic_ids`: Lista de IDs de épicos (ex: `1,2,3`)

**Response:**
```json
[
  {
    "id": 1,
    "request_id": "uuid-da-requisição",
    "project_id": 123,
    "project_uuid": "uuid-do-projeto",
    "title": "Título do Épico",
    "description": "Descrição do épico",
    "version": 1,
    "is_active": true,
    "enrichment_status": "COMPLETED",
    "tags": ["tag1", "tag2"]
  }
]
```

## Rate Limiting

O serviço implementa rate limiting para proteger contra abuso:

- **Strict**: 5 requisições por minuto
- **Normal**: 20 requisições por minuto
- **Relaxed**: 100 requisições por minuto
- **Estimation**: 10 requisições por minuto
- **Trigger**: 5 requisições por minuto

Quando o limite é excedido, a resposta inclui headers informativos:

```
HTTP/1.1 429 Too Many Requests
X-RateLimit-Limit: 5
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1640995200
Retry-After: 60
```

## Circuit Breaker

O serviço implementa circuit breaker para chamadas à API principal:

- **Estado Fechado**: Operação normal
- **Estado Aberto**: Falhas em cascata prevenidas
- **Estado Semi-Aberto**: Testando recuperação

## Cache

O serviço utiliza cache Redis (com fallback para memória) para:

- Tokens de autenticação
- Prompts e configurações
- Rate limiting
- Estatísticas

## Status Codes

- `200 OK`: Sucesso
- `201 Created`: Recurso criado
- `400 Bad Request`: Dados inválidos
- `401 Unauthorized`: Autenticação necessária
- `403 Forbidden`: Permissão negada
- `404 Not Found`: Recurso não encontrado
- `429 Too Many Requests`: Rate limit excedido
- `500 Internal Server Error`: Erro interno
- `503 Service Unavailable`: Serviço indisponível

## Exemplos de Uso

### 1. Processamento Completo

```bash
# 1. Estimar custos
curl -X POST "http://localhost:8000/api/v1/estimate" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Texto longo para processamento...",
    "project_id": 123
  }'

# 2. Disparar processamento
curl -X POST "http://localhost:8000/api/v1/preprocess" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "team_project_id": 123,
    "project_uuid": "uuid-do-projeto",
    "text": "Texto longo para processamento...",
    "language": "português",
    "perform_anonymization": true
  }'

# 3. Monitorar status
curl -X GET "http://localhost:8000/api/v1/status/<request_id>" \
  -H "Authorization: Bearer <token>"
```

### 2. Orquestração Hierárquica

```bash
# Disparar geração de features a partir de épicos
curl -X POST "http://localhost:8000/api/v1/orchestrate" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "project_uuid": "uuid-do-projeto",
    "parent_artifact_type": "epic",
    "parent_artifact_ids": [1, 2, 3],
    "child_artifact_type_to_generate": "feature",
    "language": "português",
    "use_anonymization": true
  }'
```

### 3. Monitoramento

```bash
# Health check completo
curl -X GET "http://localhost:8000/api/v1/health" \
  -H "Authorization: Bearer <token>"

# Estatísticas do cache
curl -X GET "http://localhost:8000/api/v1/health/cache" \
  -H "Authorization: Bearer <token>"

# Estatísticas dos circuit breakers
curl -X GET "http://localhost:8000/api/v1/health/circuit-breakers" \
  -H "Authorization: Bearer <token>"
```

## Configuração

### Variáveis de Ambiente

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/db

# Celery
CELERY_BROKER_URL=amqp://user:pass@localhost:5672//
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# RabbitMQ
RABBITMQ_HOST=localhost
RABBITMQ_USER=user
RABBITMQ_PASSWORD=pass

# LLM
OPENAI_API_KEY=your-openai-key
GEMINI_API_KEY=your-gemini-key
CHOSEN_LLM=openai

# Cache
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# Authentication
SECRET_KEY=your-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=30

# API Main
API_MAIN_BASE_URL=http://localhost:8000

# Circuit Breaker
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=60
```

## Troubleshooting

### Problemas Comuns

1. **Rate Limit Excedido**
   - Aguarde o tempo especificado no header `Retry-After`
   - Considere implementar retry com backoff exponencial

2. **Circuit Breaker Aberto**
   - Verifique se a API principal está funcionando
   - Use o endpoint `/health/circuit-breakers/reset` para reset manual

3. **Falhas de Autenticação**
   - Verifique se o token JWT é válido
   - Confirme se o token não expirou

4. **Falhas de Processamento**
   - Verifique os logs do Celery
   - Monitore o status via endpoint `/status/{request_id}`

### Logs

O serviço utiliza logging estruturado. Configure o nível de log via `LOG_LEVEL`:

- `DEBUG`: Logs detalhados para desenvolvimento
- `INFO`: Logs informativos (padrão)
- `WARNING`: Apenas avisos e erros
- `ERROR`: Apenas erros

### Métricas

O serviço expõe métricas via endpoints de health check:

- Status dos serviços
- Estatísticas de cache
- Estado dos circuit breakers
- Rate limiting

## Suporte

Para suporte técnico ou dúvidas sobre a API, consulte:

1. Logs do serviço
2. Documentação do código
3. Testes unitários e de integração
4. Endpoints de health check 