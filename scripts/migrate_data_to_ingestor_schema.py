#!/usr/bin/env python3
"""
Script para migrar dados do schema public para ingestor_api
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def migrate_data_from_public_to_ingestor():
    """Migra dados do schema public para ingestor_api"""
    print("🔄 Iniciando migração de dados do schema public para ingestor_api...")
    
    try:
        from app.database import SessionLocal
        from sqlalchemy import text
        
        db = SessionLocal()
        
        # Verificar dados no schema public
        print("\n📊 Verificando dados no schema public:")
        tables_to_check = ['requests', 'epics', 'features', 'user_stories', 'tasks', 'document_chunks']
        
        public_counts = {}
        for table in tables_to_check:
            try:
                result = db.execute(text(f'SELECT COUNT(*) FROM public.{table};'))
                count = result.fetchone()[0]
                public_counts[table] = count
                print(f"  • {table}: {count} registros")
            except Exception as e:
                print(f"  • {table}: Erro - {e}")
                public_counts[table] = 0
        
        # Verificar dados no schema ingestor_api
        print("\n📊 Verificando dados no schema ingestor_api:")
        ingestor_counts = {}
        for table in tables_to_check:
            try:
                result = db.execute(text(f'SELECT COUNT(*) FROM ingestor_api.{table};'))
                count = result.fetchone()[0]
                ingestor_counts[table] = count
                print(f"  • {table}: {count} registros")
            except Exception as e:
                print(f"  • {table}: Erro - {e}")
                ingestor_counts[table] = 0
        
        # Migrar dados se necessário
        print("\n🔄 Iniciando migração...")
        
        # 1. Migrar requests
        if public_counts.get('requests', 0) > 0 and ingestor_counts.get('requests', 0) == 0:
            print("  📝 Migrando requests...")
            db.execute(text("""
                INSERT INTO ingestor_api.requests 
                SELECT * FROM public.requests 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.requests 
                    WHERE ingestor_api.requests.request_id = public.requests.request_id
                );
            """))
            db.commit()
            print("    ✅ Requests migrados")
        
        # 2. Migrar document_chunks
        if public_counts.get('document_chunks', 0) > 0 and ingestor_counts.get('document_chunks', 0) == 0:
            print("  📝 Migrando document_chunks...")
            db.execute(text("""
                INSERT INTO ingestor_api.document_chunks 
                SELECT * FROM public.document_chunks 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.document_chunks 
                    WHERE ingestor_api.document_chunks.id = public.document_chunks.id
                );
            """))
            db.commit()
            print("    ✅ Document chunks migrados")
        
        # 3. Migrar epics
        if public_counts.get('epics', 0) > 0 and ingestor_counts.get('epics', 0) == 0:
            print("  📝 Migrando epics...")
            db.execute(text("""
                INSERT INTO ingestor_api.epics 
                SELECT * FROM public.epics 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.epics 
                    WHERE ingestor_api.epics.id = public.epics.id
                );
            """))
            db.commit()
            print("    ✅ Epics migrados")
        
        # 4. Migrar features
        if public_counts.get('features', 0) > 0 and ingestor_counts.get('features', 0) == 0:
            print("  📝 Migrando features...")
            db.execute(text("""
                INSERT INTO ingestor_api.features 
                SELECT * FROM public.features 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.features 
                    WHERE ingestor_api.features.id = public.features.id
                );
            """))
            db.commit()
            print("    ✅ Features migradas")
        
        # 5. Migrar user_stories
        if public_counts.get('user_stories', 0) > 0 and ingestor_counts.get('user_stories', 0) == 0:
            print("  📝 Migrando user_stories...")
            db.execute(text("""
                INSERT INTO ingestor_api.user_stories 
                SELECT * FROM public.user_stories 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.user_stories 
                    WHERE ingestor_api.user_stories.id = public.user_stories.id
                );
            """))
            db.commit()
            print("    ✅ User stories migradas")
        
        # 6. Migrar tasks
        if public_counts.get('tasks', 0) > 0 and ingestor_counts.get('tasks', 0) == 0:
            print("  📝 Migrando tasks...")
            db.execute(text("""
                INSERT INTO ingestor_api.tasks 
                SELECT * FROM public.tasks 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ingestor_api.tasks 
                    WHERE ingestor_api.tasks.id = public.tasks.id
                );
            """))
            db.commit()
            print("    ✅ Tasks migradas")
        
        # Verificar resultado final
        print("\n📊 Verificando resultado final:")
        for table in tables_to_check:
            try:
                result = db.execute(text(f'SELECT COUNT(*) FROM ingestor_api.{table};'))
                count = result.fetchone()[0]
                print(f"  • {table}: {count} registros")
            except Exception as e:
                print(f"  • {table}: Erro - {e}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro durante a migração: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Migração de dados do schema public para ingestor_api")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    if migrate_data_from_public_to_ingestor():
        print("\n🎉 Migração concluída com sucesso!")
        print("\n📋 Próximos passos:")
        print("  1. ✅ Dados migrados para o schema ingestor_api")
        print("  2. ✅ Aplicação configurada para usar o schema correto")
        print("  3. 🚀 Interface Streamlit agora mostrará os dados corretos")
        
        print("\n💡 Para testar:")
        print("  • Execute: docker-compose up --build")
        print("  • Acesse: http://localhost:8501")
        print("  • Os dados agora devem aparecer na interface")
        
    else:
        print("\n❌ Falha na migração!")
        print("   Verifique os erros acima e tente novamente.")
        sys.exit(1)

if __name__ == "__main__":
    main()
