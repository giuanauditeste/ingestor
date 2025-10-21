#!/usr/bin/env python3
"""
Script para Testar a Nova Estratégia "Chunks First"
==================================================

Este script testa se a nova estratégia de pensamento está funcionando:
1. Gera features com a nova estratégia
2. Analisa a qualidade e cobertura dos chunks
3. Compara com os resultados anteriores

Uso: poetry run python scripts/test_chunk_first_strategy.py [epic_id]
"""

import sys
import time
import json
import requests
import argparse
import pika
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Adicionar o diretório raiz do projeto ao path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.database import SessionLocal
from app.models import Epic, Feature, DocumentChunk
from app.utils.feature_quality_analyzer import AdvancedFeatureQualityAnalyzer, AdvancedFeatureQualityReport
from app.core.config import settings

def archive_existing_features(epic_id: int):
    """Arquiva features existentes marcando-as como inativas (não deleta)."""
    print(f"📦 Arquivando features existentes para épico ID {epic_id}...")
    
    with SessionLocal() as db:
        try:
            # Buscar features ativas
            features = db.query(Feature).filter(
                Feature.parent == epic_id,
                Feature.is_active == True
            ).all()
            
            if not features:
                print("✅ Nenhuma feature ativa para arquivar.")
                return
            
            # Marcar como inativas (arquivar)
            for feature in features:
                feature.is_active = False
                feature.updated_at = datetime.now()
            
            db.commit()
            print(f"✅ {len(features)} features arquivadas com sucesso.")
            print("💡 Features antigas foram preservadas no histórico (is_active=False)")
            
        except Exception as e:
            print(f"❌ Erro ao arquivar features: {e}")
            db.rollback()

def get_epic_from_database(epic_id: int) -> Optional[Dict[str, Any]]:
    """Busca um épico no banco de dados."""
    print(f"🔍 Buscando épico ID {epic_id} no banco de dados...")
    
    with SessionLocal() as db:
        try:
            epic = db.query(Epic).filter(Epic.id == epic_id).first()
            if epic:
                epic_data = {
                    "id": epic.id,
                    "title": epic.title,
                    "description": epic.description,
                    "tags": epic.tags,
                    "session_id": epic.session_id
                }
                print(f"✅ Épico encontrado: '{epic.title}'")
                return epic_data
            else:
                print(f"❌ Épico ID {epic_id} não encontrado.")
                return None
        except Exception as e:
            print(f"❌ Erro ao buscar épico: {e}")
            return None

def get_context_chunks_for_epic(session_id: str) -> List[Dict[str, Any]]:
    """Busca chunks de contexto para um épico."""
    print(f"🔍 Buscando chunks de contexto para session_id {session_id}...")
    
    with SessionLocal() as db:
        try:
            chunks = db.query(DocumentChunk).filter(DocumentChunk.session_id == session_id).all()
            context_chunks = []
            
            for chunk in chunks:
                context_chunks.append({
                    "id": chunk.id,
                    "content": chunk.chunk_text_original,
                    "chunk_index": chunk.chunk_index,
                    "metadata": chunk.metadata
                })
            
            print(f"✅ Encontrados {len(context_chunks)} chunks de contexto.")
            return context_chunks
        except Exception as e:
            print(f"❌ Erro ao buscar chunks: {e}")
            return []

def get_features_for_epic(epic_id: int) -> List[Dict[str, Any]]:
    """Busca features ativas geradas para um épico."""
    print(f"🔍 Verificando features ativas para épico ID {epic_id}...")
    
    with SessionLocal() as db:
        try:
            features = db.query(Feature).filter(
                Feature.parent == epic_id,
                Feature.is_active == True,
                Feature.parent_type == 'epic'
            ).all()
            features_data = []
            
            for feature in features:
                features_data.append({
                    "id": feature.id,
                    "title": feature.title,
                    "description": feature.description,
                    "acceptance_criteria": feature.acceptance_criteria,
                    "summary": feature.summary,
                    "is_active": feature.is_active,
                    "created_at": feature.created_at.isoformat() if feature.created_at else None
                })
            
            print(f"✅ Encontradas {len(features_data)} features ativas.")
            return features_data
        except Exception as e:
            print(f"❌ Erro ao buscar features: {e}")
            return []

def generate_features_via_api(epic_data: Dict[str, Any]) -> Optional[str]:
    """Gera features via API usando a nova estratégia."""
    print(f"\n🚀 Gerando features via API com estratégia 'Chunks First'...")
    
    api_url = "http://localhost:8001/api/v1/generate"
    payload = {
        "parent": epic_data["id"],
        "parent_type": "epic",
        "artifact_type": "feature",
        "task_type": "feature",
        "language": "português"
    }
    
    print(f"📤 Enviando requisição para: {api_url}")
    print(f"📋 Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(api_url, json=payload, timeout=45)
        print(f"📊 Status Code: {response.status_code}")
        
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"✅ Requisição enviada com sucesso!")
            print(f"   Request ID: {result.get('request_id', 'N/A')}")
            return result.get('request_id')
        else:
            print(f"❌ Erro na API: {response.status_code}")
            print(f"   Resposta: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Erro na requisição: {e}")
        return None

def wait_for_request_completion(request_id: str, timeout: int = 45) -> bool:
    """Aguarda uma mensagem de conclusão do RabbitMQ."""
    print(f"⏳ Aguardando notificação de conclusão via RabbitMQ (timeout: {timeout}s)...")
    
    connection = None
    try:
        credentials = pika.PlainCredentials(settings.RABBITMQ_USER, settings.RABBITMQ_PASSWORD)
        parameters = pika.ConnectionParameters(
            host=settings.RABBITMQ_HOST,
            credentials=credentials
        )
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()

        queue_name = settings.RABBITMQ_GENERATION_STATUS_QUEUE
        channel.queue_declare(queue=queue_name, durable=True)

        start_time = time.time()
        while time.time() - start_time < timeout:
            method_frame, header_frame, body = channel.basic_get(queue=queue_name, auto_ack=False)
            if method_frame:
                message = json.loads(body)
                msg_request_id = message.get("request_id")

                # Se a mensagem é a que esperamos, processa e sai
                if msg_request_id == request_id:
                    channel.basic_ack(method_frame.delivery_tag)
                    final_status = message.get("status")
                    if final_status == "completed":
                        print(f"✅ Notificação recebida: Geração concluída para ReqID {request_id}!")
                        return True
                    else:
                        print(f"❌ Notificação recebida: Falha na geração para ReqID {request_id}. Status: {final_status}")
                        return False
                else:
                    # Se não for a mensagem, devolve para a fila (requeue)
                    channel.basic_nack(method_frame.delivery_tag, requeue=True)
            
            # Pequeno sleep para não sobrecarregar o CPU
            time.sleep(1)

        print(f"⏰ Timeout atingido ({timeout}s) esperando por notificação do RabbitMQ.")
        return False

    except pika.exceptions.AMQPConnectionError as e:
        print(f"❌ Erro de conexão com RabbitMQ: {e}")
        return False
    except Exception as e:
        print(f"❌ Erro inesperado ao aguardar notificação: {e}")
        return False
    finally:
        if connection and connection.is_open:
            connection.close()

def analyze_features_quality(epic_data: Dict[str, Any], features: List[Dict[str, Any]], context_chunks: List[Dict[str, Any]]) -> Optional[AdvancedFeatureQualityReport]:
    """Analisa a qualidade das features geradas."""
    print(f"🔬 Analisando {len(features)} features...")
    
    try:
        analyzer = AdvancedFeatureQualityAnalyzer()
        
        # Preparar dados para análise
        analysis_data = {
            "epic": epic_data,
            "features": features,
            "context_chunks": context_chunks
        }
        
        # Converter chunks para lista de strings
        chunks_text = [chunk['content'] for chunk in context_chunks]
        
        # Executar análise
        quality_report = analyzer.analyze(epic_data, features, chunks_text)
        
        if quality_report:
            print("✅ Análise de qualidade concluída!")
            return quality_report
        else:
            print("❌ Falha na análise de qualidade.")
            return None
            
    except Exception as e:
        print(f"❌ Erro durante análise: {e}")
        return None

def generate_executive_report(quality_report: AdvancedFeatureQualityReport, output_path: Path, epic_data: Dict[str, Any], num_features: int, timestamp: str):
    """Gera relatório executivo em Markdown."""
    print(f"📄 Gerando relatório executivo...")
    
    overall_score = quality_report.overall_score
    status = "🟢 EXCELENTE" if overall_score >= 4.0 else "🟡 BOM" if overall_score >= 3.0 else "🔴 PRECISA DE MELHORIAS"
    
    report_content = f"""# Relatório Executivo de Qualidade das Features - Estratégia "Chunks First"

**Épico Analisado:** {epic_data.get('title', 'N/A')} (ID: {epic_data.get('id', 'N/A')})  
**Data da Análise:** {timestamp}  
**Status Geral:** {status}
**Estratégia:** Chunks First (Extrair tudo dos chunks, depois filtrar pelo épico)

## 📊 Resumo Executivo

| Métrica | Pontuação | Status |
|---------|-----------|--------|
| **Cobertura de Escopo** | {quality_report.scope_coverage_score:.1f}/5.0 | {'🟢' if quality_report.scope_coverage_score >= 4.0 else '🟡' if quality_report.scope_coverage_score >= 3.0 else '🔴'} |
| **Granularidade** | {quality_report.granularity_score:.1f}/5.0 | {'🟢' if quality_report.granularity_score >= 4.0 else '🟡' if quality_report.granularity_score >= 3.0 else '🔴'} |
| **Relevância** | {quality_report.relevance_score:.1f}/5.0 | {'🟢' if quality_report.relevance_score >= 4.0 else '🟡' if quality_report.relevance_score >= 3.0 else '🔴'} |
| **Fidelidade ao Épico** | {quality_report.epic_fidelity_score:.1f}/5.0 | {'🟢' if quality_report.epic_fidelity_score >= 4.0 else '🟡' if quality_report.epic_fidelity_score >= 3.0 else '🔴'} |
| **Viabilidade Técnica** | {quality_report.technical_feasibility_score:.1f}/5.0 | {'🟢' if quality_report.technical_feasibility_score >= 4.0 else '🟡' if quality_report.technical_feasibility_score >= 3.0 else '🔴'} |
| **Experiência do Usuário** | {quality_report.user_experience_score:.1f}/5.0 | {'🟢' if quality_report.user_experience_score >= 4.0 else '🟡' if quality_report.user_experience_score >= 3.0 else '🔴'} |
| **Alinhamento de Negócio** | {quality_report.business_alignment_score:.1f}/5.0 | {'🟢' if quality_report.business_alignment_score >= 4.0 else '🟡' if quality_report.business_alignment_score >= 3.0 else '🔴'} |
| **Cobertura dos Chunks** | {quality_report.chunk_coverage_score:.1f}/5.0 | {'🟢' if quality_report.chunk_coverage_score >= 4.0 else '🟡' if quality_report.chunk_coverage_score >= 3.0 else '🔴'} |
| **PONTUAÇÃO GERAL** | **{overall_score:.1f}/5.0** | **{status}** |

## 🎯 Principais Insights

### ✅ Pontos Fortes
- **Cobertura de Escopo:** {quality_report.scope_coverage_analysis}
- **Granularidade:** {quality_report.granularity_analysis}
- **Relevância:** {quality_report.relevance_analysis}

### ⚠️ Áreas de Melhoria
- **Cobertura dos Chunks:** {quality_report.chunk_coverage_analysis}
- **Fidelidade ao Épico:** {quality_report.epic_fidelity_analysis}
- **Viabilidade Técnica:** {quality_report.technical_feasibility_analysis}

## 👥 Feedback das Personas

### 🎯 Product Owner
{quality_report.product_owner_feedback}

### 🔧 Tech Lead
{quality_report.tech_lead_feedback}

### 🎨 UX Designer
{quality_report.ux_designer_feedback}

### 📊 Business Analyst
{quality_report.business_analyst_feedback}

## 🚨 Problemas Identificados

### Funcionalidades Faltantes
{chr(10).join([f"- {func}" for func in quality_report.missing_functionalities]) if quality_report.missing_functionalities else "- Nenhuma funcionalidade crítica faltante identificada"}

### Funcionalidades Perdidas dos Chunks
{chr(10).join([f"- {func}" for func in quality_report.missed_chunk_functionalities]) if quality_report.missed_chunk_functionalities else "- Nenhuma funcionalidade dos chunks foi perdida"}

### Features Redundantes
{chr(10).join([f"- {feat}" for feat in quality_report.redundant_features]) if quality_report.redundant_features else "- Nenhuma redundância identificada"}

### Problemas de Escopo
{chr(10).join([f"- {issue}" for issue in quality_report.scope_creep_issues]) if quality_report.scope_creep_issues else "- Nenhum problema de escopo identificado"}

## 🎯 Recomendações Acionáveis

### Melhorias Imediatas
{chr(10).join([f"{i+1}. {improvement}" for i, improvement in enumerate(quality_report.immediate_improvements)])}

### Recomendações Estratégicas
{chr(10).join([f"{i+1}. {recommendation}" for i, recommendation in enumerate(quality_report.strategic_recommendations)])}

### Otimizações de Prompt
{chr(10).join([f"{i+1}. {suggestion}" for i, suggestion in enumerate(quality_report.prompt_optimization_suggestions)])}

## 📈 Próximos Passos

1. **Revisar** as funcionalidades faltantes identificadas
2. **Implementar** as melhorias imediatas sugeridas
3. **Ajustar** os prompts de geração conforme recomendado
4. **Monitorar** a qualidade das próximas gerações de features
5. **Reavaliar** em 2-3 iterações para medir melhorias

---
*Relatório gerado automaticamente pelo Sistema de Análise de Qualidade de Features - Estratégia "Chunks First"*
"""
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(report_content)

def main():
    parser = argparse.ArgumentParser(description="Teste da Estratégia 'Chunks First' para Features.")
    parser.add_argument("epic_id", type=int, nargs='?', default=117, help="O ID do épico a ser analisado (padrão: 117).")
    parser.add_argument("--force-regenerate", action="store_true", help="Força a exclusão e regeneração das features para o épico.")
    
    args = parser.parse_args()
    
    print("🚀 Testando Estratégia 'Chunks First' para Features")
    print("=" * 60)
    
    epic_id = args.epic_id
    print(f"🎯 Analisando épico ID: {epic_id}")
    print(f"🔄 Estratégia: Extrair TUDO dos chunks, depois filtrar pelo épico")

    if args.force_regenerate:
        print("⚡ Opção --force-regenerate ativada.")
        archive_existing_features(epic_id)

    # 1. Buscar épico no banco
    epic_data = get_epic_from_database(epic_id)
    if not epic_data:
        print(f"❌ Épico ID {epic_id} não encontrado. Encerrando.")
        return

    # 2. Verificar features existentes
    features = get_features_for_epic(epic_id)

    # 3. Se não há features, gerar via API (ou se a regeneração for forçada)
    if not features or args.force_regenerate:
        if args.force_regenerate:
            print("🔄 Forçando a regeneração de features via API...")
        else:
            print("🔄 Nenhuma feature encontrada. Iniciando geração via API...")
        
        request_id = generate_features_via_api(epic_data)
        
        if request_id:
            if wait_for_request_completion(request_id):
                # Após a conclusão, buscar as features novamente
                features = get_features_for_epic(epic_id)
            else:
                print("❌ Falha ou timeout na geração de features. Não há features para analisar.")
                return
        else:
            print("❌ Falha ao iniciar a geração de features via API.")
            return

    if not features:
        print("⚠️  Timeout na geração. Analisando features existentes (se houver).")
        features = get_features_for_epic(epic_id)
        if not features:
            print("❌ Nenhuma feature encontrada para análise após a geração/timeout. Encerrando.")
            return

    # 4. Buscar chunks de contexto
    context_chunks = get_context_chunks_for_epic(epic_data['session_id'])

    # 5. Analisar a qualidade das features
    print(f"🔬 Analisando {len(features)} features...")
    quality_report = analyze_features_quality(epic_data, features, context_chunks)

    if quality_report:
        # 6. Gerar relatórios
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = Path("feature_quality_analysis_results")
        output_dir.mkdir(exist_ok=True)

        json_report_path = output_dir / f"chunk_first_analysis_epic_{epic_id}_{timestamp}.json"
        markdown_report_path = output_dir / f"chunk_first_executive_epic_{epic_id}_{timestamp}.md"

        with open(json_report_path, "w", encoding="utf-8") as f:
            json.dump(quality_report.__dict__, f, ensure_ascii=False, indent=2)
        print(f"📄 Relatório JSON salvo: {json_report_path}")

        generate_executive_report(quality_report, markdown_report_path, epic_data, len(features), timestamp)
        print(f"📄 Relatório Markdown salvo: {markdown_report_path}")

        overall_score = quality_report.overall_score
        status = "🟢 EXCELENTE" if overall_score >= 4.0 else "🟡 BOM" if overall_score >= 3.0 else "🔴 PRECISA DE MELHORIAS"

        print("\n" + "=" * 60)
        print("📊 RESUMO DA ANÁLISE - ESTRATÉGIA 'CHUNKS FIRST'")
        print("=" * 60)
        print(f"Épico: {epic_data.get('title', 'N/A')}")
        print(f"Features analisadas: {len(features)}")
        print(f"Pontuação geral: {overall_score:.1f}/5.0")
        print(f"Status: {status}")
        print(f"Relatórios salvos em: {output_dir}/")
        print("✅ Análise concluída com sucesso!")
    else:
        print("❌ Falha na análise de qualidade.")

if __name__ == "__main__":
    main()
