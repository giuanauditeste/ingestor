# 🌐 MIGRAÇÃO PARA BANCO NA NUVEM - RESUMO COMPLETO

## 📋 **Histórico de Alterações no Banco Local**

### **1. Criação do Schema `ingestor_api`**
- ✅ Schema isolado criado para não interferir com dados de produção
- ✅ Todas as tabelas criadas usando SQLAlchemy models
- ✅ Search path configurado: `ingestor_api, public`

### **2. Tabelas Criadas (16 tabelas)**
```
prompt_templates     - Templates de prompts para LLM
requests            - Requisições de processamento
document_chunks     - Chunks de documentos
epics               - Épicos detectados
artifact_chunks     - Chunks de artefatos
epic_consolidation_temp - Tabela temporária para consolidação
processing_events   - Eventos de processamento
features            - Features geradas
tasks               - Tasks geradas
user_stories        - User Stories geradas
bugs                - Bugs reportados
issues              - Issues reportados
pbis                - Product Backlog Items
test_cases          - Casos de teste
actions             - Ações do sistema
wbs                 - Work Breakdown Structure
```

### **3. Correções de Colunas**
- ✅ **Coluna `parent`**: Não pode ser nula na tabela `requests`
- ✅ **Coluna `language`**: Configurada para códigos de idioma (pt, en, es)
- ✅ **Coluna `is_active`**: Para controle de versões de prompts
- ✅ **Colunas de tokens**: `prompt_tokens`, `completion_tokens`

### **4. Prompts Migrados**
- ✅ **45 prompts ativos** exportados do banco local
- ✅ Templates para: epic_detection, epic_enrichment, user_story, feature, task
- ✅ Idiomas: português (pt), inglês (en), espanhol (es)

### **5. Configurações de Tokens Corrigidas**
- ✅ `MAX_TOKENS_OUTPUT_ORCHESTRATION`: 4000 (para user stories)
- ✅ `MAX_TOKENS_OUTPUT_ENRICHMENT`: 2000 (para epic enrichment)
- ✅ `MAX_TOKENS_OUTPUT_DETECTION`: 1800 (para epic detection)

## 🚨 **Problemas Identificados no Banco na Nuvem**

### **1. Problema de Autenticação**
```
FATAL: password authentication failed for user "webadmin"
```

### **2. Possíveis Causas**
- ❌ **Senha incorreta**: `CDgmd5xQQk` pode estar errada
- ❌ **Usuário incorreto**: `webadmin` pode não existir
- ❌ **Banco incorreto**: `postgres` pode não ser o banco correto
- ❌ **Permissões**: Usuário pode não ter permissão para criar schemas

## 🔧 **Soluções Propostas**

### **Opção 1: Verificar Credenciais**
1. **Confirmar usuário e senha** com o provedor do banco na nuvem
2. **Verificar nome do banco** (pode ser diferente de `postgres`)
3. **Confirmar permissões** para criar schemas e tabelas

### **Opção 2: Usar Banco Local Temporariamente**
1. **Manter banco local** funcionando
2. **Migrar dados** quando credenciais estiverem corretas
3. **Testar aplicação** localmente primeiro

### **Opção 3: Criar Script de Migração Manual**
1. **Exportar dados** do banco local
2. **Criar script SQL** para importação
3. **Executar manualmente** no banco na nuvem

## 📊 **Scripts Criados**

### **1. `scripts/migrate_to_cloud.py`**
- ✅ Testa conexão com banco na nuvem
- ✅ Cria schema `ingestor_api`
- ✅ Cria todas as tabelas
- ✅ Migra prompts
- ✅ Verifica migração

### **2. `scripts/test_cloud_connection.py`**
- ✅ Testa diferentes configurações de conexão
- ✅ Identifica problemas de autenticação
- ✅ Sugere configurações corretas

### **3. `scripts/update_env_for_cloud.py`**
- ✅ Atualiza `.env` com configuração do banco na nuvem
- ✅ Corrige limites de tokens
- ✅ Configura schema correto

## 🎯 **Próximos Passos Recomendados**

### **1. Verificar Credenciais**
```bash
# Testar conexão manual
psql -h node230859-newdatabase.sp1.br.saveincloud.net.br -p 11330 -U webadmin -d postgres
```

### **2. Confirmar Configuração**
- ✅ **Host**: `node230859-newdatabase.sp1.br.saveincloud.net.br`
- ✅ **Porta**: `11330`
- ✅ **Usuário**: `webadmin`
- ✅ **Senha**: `CDgmd5xQQk`
- ✅ **Banco**: `postgres`

### **3. Executar Migração**
```bash
# Quando credenciais estiverem corretas
docker exec preprocess_api_service python /app/scripts/migrate_to_cloud.py
```

### **4. Reiniciar Aplicação**
```bash
docker-compose down
docker-compose up --build
```

## 📋 **Arquivos Modificados**

1. **`.env`** - Configuração do banco na nuvem
2. **`scripts/migrate_to_cloud.py`** - Script de migração completo
3. **`scripts/test_cloud_connection.py`** - Teste de conexão
4. **`scripts/update_env_for_cloud.py`** - Atualização de configuração

## ⚠️ **Observações Importantes**

1. **Backup**: Sempre fazer backup antes de migrar
2. **Teste**: Testar em ambiente de desenvolvimento primeiro
3. **Credenciais**: Verificar com provedor do banco na nuvem
4. **Permissões**: Confirmar permissões para criar schemas
5. **Rede**: Verificar conectividade de rede

---

**🎯 A migração está pronta, mas precisa de credenciais corretas para o banco na nuvem!**
