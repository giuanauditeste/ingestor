#!/usr/bin/env python3
"""
Script principal de migração completa para o novo schema 'ingestor_api'.
Este script executa toda a migração: criação do schema, tabelas, inserção de prompts e configuração.
"""

import os
import sys
import subprocess
from datetime import datetime

def run_script(script_name, description):
    """Executa um script Python e retorna o resultado"""
    print(f"\n{'='*60}")
    print(f"🚀 {description}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run([
            sys.executable, 
            f"scripts/{script_name}"
        ], capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        
        if result.returncode == 0:
            print("✅ Sucesso!")
            if result.stdout:
                print(result.stdout)
        else:
            print("❌ Erro!")
            if result.stderr:
                print(result.stderr)
            return False
            
    except Exception as e:
        print(f"❌ Erro ao executar script: {e}")
        return False
    
    return True

def main():
    """Função principal de migração completa"""
    print("🎯 MIGRAÇÃO COMPLETA PARA SCHEMA 'ingestor_api'")
    print(f"📅 Iniciado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\nEste script irá:")
    print("1. Criar o schema 'ingestor_api'")
    print("2. Criar todas as tabelas necessárias")
    print("3. Exportar prompts ativos do banco atual")
    print("4. Configurar a aplicação para usar o novo schema")
    
    # Confirmar execução
    response = input("\nDeseja continuar? (s/N): ").strip().lower()
    if response not in ['s', 'sim', 'y', 'yes']:
        print("❌ Migração cancelada pelo usuário")
        return
    
    # Lista de scripts para executar
    migration_steps = [
        ("create_ingestor_schema.py", "Criando schema e tabelas"),
        ("export_active_prompts.py", "Exportando prompts ativos"),
        ("configure_ingestor_schema.py", "Configurando aplicação")
    ]
    
    success_count = 0
    
    for script_name, description in migration_steps:
        if run_script(script_name, description):
            success_count += 1
        else:
            print(f"\n❌ Falha na etapa: {description}")
            print("🛑 Migração interrompida")
            break
    
    # Resultado final
    print(f"\n{'='*60}")
    print("📊 RESULTADO DA MIGRAÇÃO")
    print(f"{'='*60}")
    
    if success_count == len(migration_steps):
        print("🎉 MIGRAÇÃO CONCLUÍDA COM SUCESSO!")
        print("\n📋 Próximos passos:")
        print("1. Execute o script SQL de inserção de prompts gerado")
        print("2. Teste a API com o novo schema")
        print("3. Verifique se todos os endpoints estão funcionando")
        print("4. Configure o deploy para usar o novo schema")
        
        print("\n📁 Arquivos gerados:")
        print("• scripts/insert_prompts_*.sql - Script de inserção de prompts")
        print("• scripts/prompts_export_*.json - Export dos prompts")
        print("• scripts/schema_config.txt - Configurações do schema")
        
    else:
        print(f"❌ MIGRAÇÃO INCOMPLETA ({success_count}/{len(migration_steps)} etapas)")
        print("\n🔧 Verifique os erros acima e execute novamente")
    
    print(f"\n📅 Finalizado em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
