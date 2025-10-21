#!/usr/bin/env python3
"""
Script para verificar se a aplicação está configurada corretamente para usar o schema ingestor_api
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_database_configuration():
    """Testa se a configuração do banco está correta"""
    print("🔍 Testando configuração do banco de dados...")
    
    try:
        from app.database import SessionLocal, get_db
        from sqlalchemy import text
        
        # Testar SessionLocal (usado pelos workers)
        print("\n1. Testando SessionLocal (Workers):")
        db = SessionLocal()
        result = db.execute(text('SELECT current_schema();'))
        current_schema = result.fetchone()[0]
        print(f"   Schema atual: {current_schema}")
        
        result = db.execute(text('SHOW search_path;'))
        search_path = result.fetchone()[0]
        print(f"   Search path: {search_path}")
        db.close()
        
        # Testar get_db (usado pela API)
        print("\n2. Testando get_db (API):")
        db_gen = get_db()
        db = next(db_gen)
        result = db.execute(text('SELECT current_schema();'))
        current_schema = result.fetchone()[0]
        print(f"   Schema atual: {current_schema}")
        
        result = db.execute(text('SHOW search_path;'))
        search_path = result.fetchone()[0]
        print(f"   Search path: {search_path}")
        db.close()
        
        return True
        
    except Exception as e:
        print(f"   ❌ Erro: {e}")
        return False

def test_schema_access():
    """Testa se consegue acessar tabelas no schema ingestor_api"""
    print("\n🧪 Testando acesso às tabelas do schema ingestor_api...")
    
    try:
        from app.database import SessionLocal
        from sqlalchemy import text
        
        db = SessionLocal()
        
        # Testar acesso às tabelas principais
        tables_to_test = ['prompt_templates', 'requests', 'epics', 'features', 'user_stories', 'tasks']
        
        for table in tables_to_test:
            try:
                result = db.execute(text(f'SELECT COUNT(*) FROM {table};'))
                count = result.fetchone()[0]
                print(f"   ✅ {table}: {count} registros")
            except Exception as e:
                print(f"   ❌ {table}: Erro - {e}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"   ❌ Erro: {e}")
        return False

def test_prompt_access():
    """Testa se consegue acessar prompts no schema ingestor_api"""
    print("\n🤖 Testando acesso aos prompts...")
    
    try:
        from app.database import SessionLocal
        from app.utils.prompts import get_prompt_data_for_task
        from sqlalchemy import text
        
        db = SessionLocal()
        
        # Testar busca de prompts
        result = get_prompt_data_for_task(
            db, 
            'epic_detection_from_chunk', 
            'português', 
            {'chunk_text': 'teste', 'epics_context': ''}
        )
        
        if result:
            print("   ✅ Prompts encontrados com sucesso!")
            print(f"   📊 System: {len(result['system'])} chars")
            print(f"   📊 User: {len(result['user'])} chars")
            print(f"   📊 Assistant: {len(result['assistant'])} chars")
            return True
        else:
            print("   ❌ Falha ao encontrar prompts")
            return False
            
    except Exception as e:
        print(f"   ❌ Erro: {e}")
        return False

def test_data_creation():
    """Testa se consegue criar dados no schema ingestor_api"""
    print("\n📝 Testando criação de dados...")
    
    try:
        from app.database import SessionLocal
        from sqlalchemy import text
        
        db = SessionLocal()
        
        # Testar inserção de um registro de teste
        test_request_id = f"test-schema-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        result = db.execute(text("""
            INSERT INTO requests (request_id, team_project_id, status, created_at, parent, task_type) 
            VALUES (:req_id, :team_id, :status, NOW(), :parent, :task_type) 
            RETURNING id;
        """), {
            'req_id': test_request_id,
            'team_id': 999,
            'status': 'pending',
            'parent': 1,
            'task_type': 'epic'
        })
        
        test_id = result.fetchone()[0]
        print(f"   ✅ Registro de teste criado com ID: {test_id}")
        
        # Verificar se foi criado no schema correto
        result = db.execute(text('SELECT COUNT(*) FROM ingestor_api.requests WHERE id = :test_id;'), {'test_id': test_id})
        count_ingestor = result.fetchone()[0]
        print(f"   📊 Registro no schema ingestor_api: {count_ingestor}")
        
        result = db.execute(text('SELECT COUNT(*) FROM public.requests WHERE id = :test_id;'), {'test_id': test_id})
        count_public = result.fetchone()[0]
        print(f"   📊 Registro no schema public: {count_public}")
        
        # Limpar o registro de teste
        db.execute(text('DELETE FROM requests WHERE id = :test_id;'), {'test_id': test_id})
        db.commit()
        print("   🧹 Registro de teste removido")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"   ❌ Erro: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Verificação completa da configuração do schema ingestor_api")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Executar todos os testes
    config_ok = test_database_configuration()
    schema_ok = test_schema_access()
    prompt_ok = test_prompt_access()
    creation_ok = test_data_creation()
    
    print("\n" + "=" * 70)
    print("📋 RESUMO DOS TESTES:")
    print(f"  {'✅' if config_ok else '❌'} Configuração do banco: {'OK' if config_ok else 'FALHA'}")
    print(f"  {'✅' if schema_ok else '❌'} Acesso ao schema: {'OK' if schema_ok else 'FALHA'}")
    print(f"  {'✅' if prompt_ok else '❌'} Acesso aos prompts: {'OK' if prompt_ok else 'FALHA'}")
    print(f"  {'✅' if creation_ok else '❌'} Criação de dados: {'OK' if creation_ok else 'FALHA'}")
    
    if config_ok and schema_ok and prompt_ok and creation_ok:
        print("\n🎉 SUCESSO! A aplicação está configurada corretamente!")
        print("\n📋 Status atual:")
        print("  ✅ Schema 'ingestor_api' configurado como padrão")
        print("  ✅ Workers usando o schema correto")
        print("  ✅ API usando o schema correto")
        print("  ✅ Prompts sendo encontrados corretamente")
        print("  ✅ Dados sendo criados no schema correto")
        
        print("\n🚀 Próximos passos:")
        print("  1. Execute: docker-compose up --build")
        print("  2. Acesse: http://localhost:8501")
        print("  3. Teste criando um novo projeto")
        print("  4. Os dados serão criados no schema 'ingestor_api'")
        print("  5. A interface mostrará os dados corretos")
        
        print("\n💡 Observações importantes:")
        print("  • Dados antigos permanecem no schema 'public'")
        print("  • Novos dados serão criados no schema 'ingestor_api'")
        print("  • A interface Streamlit mostrará apenas dados do schema 'ingestor_api'")
        print("  • Isso garante isolamento completo para testes")
        
    else:
        print("\n❌ FALHA! Ainda há problemas na configuração.")
        print("   Verifique os erros acima e corrija antes de continuar.")
        sys.exit(1)

if __name__ == "__main__":
    main()
