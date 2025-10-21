# Scripts de Migração para Schema Ingestor API

Este diretório contém scripts para migrar o banco de dados atual para um novo schema isolado `ingestor_api`, permitindo deploy sem interferir com o banco de produção.

## 📋 Scripts Disponíveis

### 1. `migrate_to_ingestor_schema.py` (Script Principal)
**Executa toda a migração de uma vez**
```bash
python scripts/migrate_to_ingestor_schema.py
```

### 2. `create_ingestor_schema.py`
**Cria o schema e todas as tabelas**
```bash
python scripts/create_ingestor_schema.py
```

### 3. `export_active_prompts.py`
**Exporta prompts ativos do banco atual**
```bash
python scripts/export_active_prompts.py
```

### 4. `configure_ingestor_schema.py`
**Configura a aplicação para usar o novo schema**
```bash
python scripts/configure_ingestor_schema.py
```

## 🚀 Processo de Migração

### Passo 1: Executar Migração Completa
```bash
cd /caminho/para/ingestor
python scripts/migrate_to_ingestor_schema.py
```

### Passo 2: Inserir Prompts
Após a migração, execute o script SQL gerado:
```bash
psql -h localhost -U usuario -d database -f scripts/insert_prompts_YYYYMMDD_HHMMSS.sql
```

### Passo 3: Verificar Configuração
```bash
python scripts/configure_ingestor_schema.py
```

## 📊 Estrutura do Novo Schema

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

## 🔧 Configuração da Aplicação

### Opção 1: Modificar DATABASE_URL
```bash
# No arquivo .env
DATABASE_URL=postgresql://user:password@host:port/database?options=-csearch_path=ingestor_api,public
```

### Opção 2: Definir Schema Padrão
```sql
ALTER DATABASE your_database_name SET search_path TO ingestor_api, public;
```

### Opção 3: Configurar na Conexão
```python
# No código da aplicação
engine = create_engine(DATABASE_URL, connect_args={"options": "-csearch_path=ingestor_api,public"})
```

## ✅ Verificação

### Verificar Schema
```sql
SELECT current_schema();
SHOW search_path;
```

### Verificar Tabelas
```sql
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'ingestor_api' 
ORDER BY table_name;
```

### Verificar Prompts
```sql
SELECT artifact_type, prompt_type, language_code, COUNT(*) 
FROM ingestor_api.prompt_templates 
GROUP BY artifact_type, prompt_type, language_code;
```

## 🚨 Troubleshooting

### Erro: "schema does not exist"
- Execute `create_ingestor_schema.py` primeiro

### Erro: "relation does not exist"
- Verifique se o search_path está configurado corretamente

### Erro: "permission denied"
- Verifique se o usuário tem permissões para criar schemas

### Prompts não encontrados
- Execute `export_active_prompts.py` e depois o script SQL gerado

## 📁 Arquivos Gerados

Após executar os scripts, você terá:

- `scripts/insert_prompts_YYYYMMDD_HHMMSS.sql` - Script de inserção de prompts
- `scripts/prompts_export_YYYYMMDD_HHMMSS.json` - Export JSON dos prompts
- `scripts/schema_config.txt` - Instruções de configuração

## 🔄 Rollback

Para voltar ao schema original:
```sql
-- Remover schema (CUIDADO!)
DROP SCHEMA IF EXISTS ingestor_api CASCADE;

-- Voltar search_path padrão
ALTER DATABASE your_database_name SET search_path TO public;
```

## 📞 Suporte

Em caso de problemas:
1. Verifique os logs de erro
2. Confirme as permissões do usuário do banco
3. Verifique se todas as dependências estão instaladas
4. Execute os scripts individualmente para identificar o problema
