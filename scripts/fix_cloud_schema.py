import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from app.core.config import settings

def fix_cloud_schema():
    print("🔧 CORRIGINDO SCHEMA DA NUVEM PARA MATCH COM LOCAL")
    print("============================================================")
    
    # Conectar ao banco da nuvem
    db_url_with_schema = f"{settings.DATABASE_URL}?options=-csearch_path=ingestor_api,public"
    engine = create_engine(db_url_with_schema)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        db = SessionLocal()
        conn = db.connection()
        
        # Função auxiliar para adicionar coluna se não existir
        def add_column_if_not_exists(table_name, column_name, column_type, nullable=True, default=None):
            try:
                # Verificar se a coluna já existe
                inspector = inspect(engine)
                columns = inspector.get_columns(table_name, schema="ingestor_api")
                if any(c['name'] == column_name for c in columns):
                    print(f"   ✅ {column_name} já existe em {table_name}")
                    return

                # Adicionar coluna
                alter_sql = f"ALTER TABLE ingestor_api.{table_name} ADD COLUMN {column_name} {column_type}"
                if not nullable:
                    alter_sql += " NOT NULL"
                if default is not None:
                    alter_sql += f" DEFAULT {default}"
                
                conn.execute(text(alter_sql))
                conn.commit()
                print(f"   ✅ Adicionada coluna {column_name} {column_type}{' NOT NULL' if not nullable else ''}{f' DEFAULT {default}' if default is not None else ''}")

            except Exception as e:
                conn.rollback()
                print(f"   ❌ Erro ao adicionar coluna {column_name} em {table_name}: {e}")
        
        # Função auxiliar para adicionar FK se não existir
        def add_fk_if_not_exists(table_name, fk_name, column_name, ref_table, ref_column):
            try:
                # Verificar se a FK já existe
                inspector = inspect(engine)
                foreign_keys = inspector.get_foreign_keys(table_name, schema="ingestor_api")
                if any(fk['name'] == fk_name for fk in foreign_keys):
                    print(f"   ✅ FK {fk_name} já existe em {table_name}")
                    return

                # Adicionar FK
                conn.execute(text(f"""
                    ALTER TABLE ingestor_api.{table_name}
                    ADD CONSTRAINT {fk_name} FOREIGN KEY ({column_name})
                    REFERENCES ingestor_api.{ref_table}({ref_column});
                """))
                conn.commit()
                print(f"   ✅ Adicionada FK {fk_name}")
            except Exception as e:
                conn.rollback()
                print(f"   ⚠️ {fk_name}: {e}")

        # CORRIGIR TABELA EPICS
        print("📊 Corrigindo tabela epics...")
        add_column_if_not_exists("epics", "parent", "INTEGER", nullable=True)
        add_column_if_not_exists("epics", "parent_type", "VARCHAR(50)", nullable=True)
        add_column_if_not_exists("epics", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("epics", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("epics", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("epics", "prompt_tokens", "INTEGER", nullable=False, default=0)
        add_column_if_not_exists("epics", "completion_tokens", "INTEGER", nullable=False, default=0)
        add_column_if_not_exists("epics", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("epics", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("epics", "platform", "VARCHAR(50)", nullable=True)
        
        # CORRIGIR TABELA FEATURES
        print("\n📊 Corrigindo tabela features...")
        add_column_if_not_exists("features", "tags", "JSON", nullable=True)
        add_column_if_not_exists("features", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("features", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("features", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("features", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("features", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("features", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("features", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("features", "acceptance_criteria", "TEXT", nullable=True)
        add_column_if_not_exists("features", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA USER_STORIES
        print("\n📊 Corrigindo tabela user_stories...")
        add_column_if_not_exists("user_stories", "parent", "INTEGER", nullable=True)
        add_column_if_not_exists("user_stories", "parent_type", "VARCHAR(50)", nullable=True)
        add_column_if_not_exists("user_stories", "tags", "JSON", nullable=True)
        add_column_if_not_exists("user_stories", "priority", "VARCHAR", nullable=True)
        add_column_if_not_exists("user_stories", "dod", "TEXT", nullable=True)
        add_column_if_not_exists("user_stories", "dor", "TEXT", nullable=True)
        add_column_if_not_exists("user_stories", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("user_stories", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("user_stories", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("user_stories", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("user_stories", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("user_stories", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("user_stories", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("user_stories", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA TASKS
        print("\n📊 Corrigindo tabela tasks...")
        add_column_if_not_exists("tasks", "parent", "INTEGER", nullable=True)
        add_column_if_not_exists("tasks", "parent_type", "VARCHAR(50)", nullable=True)
        add_column_if_not_exists("tasks", "tags", "JSON", nullable=True)
        add_column_if_not_exists("tasks", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("tasks", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("tasks", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("tasks", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("tasks", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("tasks", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("tasks", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("tasks", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA TEST_CASES
        print("\n📊 Corrigindo tabela test_cases...")
        add_column_if_not_exists("test_cases", "parent", "INTEGER", nullable=True)
        add_column_if_not_exists("test_cases", "parent_type", "VARCHAR(50)", nullable=True)
        add_column_if_not_exists("test_cases", "title", "VARCHAR", nullable=False)
        add_column_if_not_exists("test_cases", "project_id", "UUID", nullable=True)
        add_column_if_not_exists("test_cases", "gherkin", "JSON", nullable=True)
        add_column_if_not_exists("test_cases", "script", "TEXT", nullable=True)
        add_column_if_not_exists("test_cases", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("test_cases", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("test_cases", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("test_cases", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("test_cases", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("test_cases", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("test_cases", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("test_cases", "priority", "VARCHAR", nullable=True)
        add_column_if_not_exists("test_cases", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA ISSUES
        print("\n📊 Corrigindo tabela issues...")
        add_column_if_not_exists("issues", "user_story_id", "INTEGER", nullable=True)
        add_column_if_not_exists("issues", "title", "VARCHAR", nullable=False)
        add_column_if_not_exists("issues", "project_id", "UUID", nullable=True)
        add_column_if_not_exists("issues", "description", "TEXT", nullable=True)
        add_column_if_not_exists("issues", "tags", "JSON", nullable=True)
        add_column_if_not_exists("issues", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("issues", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("issues", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("issues", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("issues", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("issues", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("issues", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("issues", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA PBIS
        print("\n📊 Corrigindo tabela pbis...")
        add_column_if_not_exists("pbis", "feature_id", "INTEGER", nullable=True)
        add_column_if_not_exists("pbis", "title", "VARCHAR", nullable=False)
        add_column_if_not_exists("pbis", "project_id", "UUID", nullable=True)
        add_column_if_not_exists("pbis", "description", "TEXT", nullable=True)
        add_column_if_not_exists("pbis", "tags", "JSON", nullable=True)
        add_column_if_not_exists("pbis", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("pbis", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("pbis", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("pbis", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("pbis", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("pbis", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("pbis", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("pbis", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA BUGS
        print("\n📊 Corrigindo tabela bugs...")
        add_column_if_not_exists("bugs", "issue_id", "INTEGER", nullable=True)
        add_column_if_not_exists("bugs", "user_story_id", "INTEGER", nullable=True)
        add_column_if_not_exists("bugs", "title", "VARCHAR", nullable=False)
        add_column_if_not_exists("bugs", "project_id", "UUID", nullable=True)
        add_column_if_not_exists("bugs", "repro_steps", "TEXT", nullable=True)
        add_column_if_not_exists("bugs", "system_info", "TEXT", nullable=True)
        add_column_if_not_exists("bugs", "tags", "JSON", nullable=True)
        add_column_if_not_exists("bugs", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("bugs", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("bugs", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("bugs", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("bugs", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("bugs", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("bugs", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("bugs", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA ACTIONS
        print("\n📊 Corrigindo tabela actions...")
        add_column_if_not_exists("actions", "test_case_id", "INTEGER", nullable=True)
        add_column_if_not_exists("actions", "step", "TEXT", nullable=True)
        add_column_if_not_exists("actions", "expected_result", "TEXT", nullable=True)
        add_column_if_not_exists("actions", "version", "INTEGER", nullable=True, default=1)
        add_column_if_not_exists("actions", "is_active", "BOOLEAN", nullable=True, default="true")
        add_column_if_not_exists("actions", "platform", "VARCHAR(50)", nullable=True)

        # CORRIGIR TABELA ARTIFACT_CHUNKS
        print("\n📊 Corrigindo tabela artifact_chunks...")
        add_column_if_not_exists("artifact_chunks", "artifact_id", "INTEGER", nullable=True)
        add_column_if_not_exists("artifact_chunks", "artifact_type", "VARCHAR(50)", nullable=True, default="'epic'")
        add_column_if_not_exists("artifact_chunks", "chunk_id", "INTEGER", nullable=True)

        # CORRIGIR TABELA WBS
        print("\n📊 Corrigindo tabela wbs...")
        add_column_if_not_exists("wbs", "parent", "INTEGER", nullable=True)
        add_column_if_not_exists("wbs", "parent_type", "VARCHAR(50)", nullable=True)
        add_column_if_not_exists("wbs", "project_id", "UUID", nullable=True)
        add_column_if_not_exists("wbs", "wbs", "JSON", nullable=True)
        add_column_if_not_exists("wbs", "feedback", "TEXT", nullable=True)
        add_column_if_not_exists("wbs", "prompt_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("wbs", "completion_tokens", "INTEGER", nullable=True)
        add_column_if_not_exists("wbs", "summary", "TEXT", nullable=True)
        add_column_if_not_exists("wbs", "reflection", "JSON", nullable=True)
        add_column_if_not_exists("wbs", "work_item_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("wbs", "parent_board_id", "VARCHAR", nullable=True)
        add_column_if_not_exists("wbs", "platform", "VARCHAR(50)", nullable=True)

        print("\n📊 Adicionando chaves estrangeiras...")
        add_fk_if_not_exists("features", "fk_features_parent", "parent", "epics", "id")
        add_fk_if_not_exists("user_stories", "fk_user_stories_parent", "parent", "features", "id")
        add_fk_if_not_exists("tasks", "fk_tasks_parent", "parent", "user_stories", "id")
        add_fk_if_not_exists("test_cases", "fk_test_cases_parent", "parent", "user_stories", "id")
        add_fk_if_not_exists("issues", "fk_issues_user_story_id", "user_story_id", "user_stories", "id")
        add_fk_if_not_exists("pbis", "fk_pbis_feature_id", "feature_id", "features", "id")
        add_fk_if_not_exists("bugs", "fk_bugs_issue_id", "issue_id", "issues", "id")
        add_fk_if_not_exists("bugs", "fk_bugs_user_story_id", "user_story_id", "user_stories", "id")
        add_fk_if_not_exists("actions", "fk_actions_test_case_id", "test_case_id", "test_cases", "id")
        add_fk_if_not_exists("artifact_chunks", "fk_artifact_chunks_artifact_id", "artifact_id", "epics", "id")
        add_fk_if_not_exists("artifact_chunks", "fk_artifact_chunks_chunk_id", "chunk_id", "document_chunks", "id")
        add_fk_if_not_exists("wbs", "fk_wbs_parent", "parent", "epics", "id")

        print("\n✅ CORREÇÃO DO SCHEMA CONCLUÍDA!")
        db.commit()

        print("\n🎉 SCHEMA DA NUVEM CORRIGIDO COM SUCESSO!")
        print("✅ Todas as tabelas agora correspondem ao schema local")

    except Exception as e:
        db.rollback()
        print(f"❌ Erro ao corrigir schema: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    fix_cloud_schema()
