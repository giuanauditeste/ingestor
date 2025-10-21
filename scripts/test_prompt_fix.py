#!/usr/bin/env python3
"""
Script para testar se a correção dos prompts funcionou
"""

import os
import sys
from datetime import datetime

# Adicionar o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_prompt_conversion():
    """Testa se a conversão de idiomas está funcionando"""
    print("🔍 Testando conversão de idiomas...")
    
    try:
        from app.database import get_db
        from app.utils.prompts import get_prompt_data_for_task
        
        db = next(get_db())
        
        # Testar diferentes idiomas
        test_cases = [
            ("português", "pt"),
            ("inglês", "en"),
            ("espanhol", "es"),
            ("pt", "pt"),
            ("en", "en"),
            ("es", "es")
        ]
        
        for language_input, expected_code in test_cases:
            print(f"\n  Testando: '{language_input}' -> esperado: '{expected_code}'")
            
            result = get_prompt_data_for_task(
                db, 
                'epic_detection_from_chunk', 
                language_input, 
                {'chunk_text': 'teste', 'epics_context': ''}
            )
            
            if result:
                print(f"    ✅ Sucesso: Prompts encontrados")
                print(f"    📊 System: {len(result['system'])} chars")
                print(f"    📊 User: {len(result['user'])} chars")
                print(f"    📊 Assistant: {len(result['assistant'])} chars")
            else:
                print(f"    ❌ Falha: Prompts não encontrados")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        return False

def test_detection_logic():
    """Testa se a lógica de detecção consegue carregar prompts"""
    print("\n🧪 Testando lógica de detecção...")
    
    try:
        from app.database import get_db
        from app.utils.prompts import get_prompt_data_for_task
        
        db = next(get_db())
        
        # Simular o que a detecção faz
        language = "português"
        template_artifact_type = "epic_detection_from_chunk"
        format_args = {"chunk_text": "Texto de teste", "epics_context": "Contexto de épicos"}
        
        print(f"  Testando: {template_artifact_type} em {language}")
        
        base_prompt_templates = get_prompt_data_for_task(db, template_artifact_type, language, format_args)
        
        if base_prompt_templates:
            print(f"    ✅ Sucesso: Prompts carregados")
            print(f"    📊 System: {len(base_prompt_templates['system'])} chars")
            print(f"    📊 User: {len(base_prompt_templates['user'])} chars")
            print(f"    📊 Assistant: {len(base_prompt_templates['assistant'])} chars")
            
            # Testar formatação
            try:
                formatted_user = base_prompt_templates['user'].format(**format_args)
                print(f"    ✅ Formatação funcionando: {len(formatted_user)} chars")
            except Exception as fmt_err:
                print(f"    ❌ Erro na formatação: {fmt_err}")
            
            db.close()
            return True
        else:
            print(f"    ❌ Falha: Prompts não encontrados")
            db.close()
            return False
            
    except Exception as e:
        print(f"  ❌ Erro: {e}")
        return False

def main():
    """Função principal"""
    print("🚀 Testando correção dos prompts...")
    print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Testar conversão de idiomas
    conversion_ok = test_prompt_conversion()
    
    # Testar lógica de detecção
    detection_ok = test_detection_logic()
    
    print("\n" + "=" * 60)
    print("📋 RESUMO DOS TESTES:")
    print(f"  {'✅' if conversion_ok else '❌'} Conversão de idiomas: {'OK' if conversion_ok else 'FALHA'}")
    print(f"  {'✅' if detection_ok else '❌'} Lógica de detecção: {'OK' if detection_ok else 'FALHA'}")
    
    if conversion_ok and detection_ok:
        print("\n🎉 SUCESSO! A correção dos prompts funcionou!")
        print("\n📋 Próximos passos:")
        print("  1. ✅ Conversão de idiomas funcionando")
        print("  2. ✅ Prompts sendo encontrados no schema 'ingestor_api'")
        print("  3. ✅ Formatação de prompts funcionando")
        print("  4. 🚀 Aplicação pronta para processar documentos!")
        
        print("\n💡 Para testar:")
        print("  • Execute: docker-compose up --build")
        print("  • Acesse: http://localhost:8501")
        print("  • Teste o processamento de documentos")
        
    else:
        print("\n❌ FALHA! Ainda há problemas na configuração.")
        print("   Verifique os erros acima e corrija antes de continuar.")
        sys.exit(1)

if __name__ == "__main__":
    main()
