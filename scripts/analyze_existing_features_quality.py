#!/usr/bin/env python3
"""
Script para analisar a qualidade das features já geradas para um épico específico.
Útil quando o script de teste principal falha no timeout mas as features foram geradas.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Epic, Feature, DocumentChunk, ArtifactChunk
from app.utils.feature_quality_analyzer import AdvancedFeatureQualityAnalyzer, AdvancedFeatureQualityReport
from app.utils.prompt_utils import get_optimal_chunks_for_features
from datetime import datetime
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

def get_epic_data(epic_id: int) -> Optional[Dict[str, Any]]:
    """Busca dados do épico."""
    with SessionLocal() as db:
        epic = db.query(Epic).filter(Epic.id == epic_id).first()
        if not epic:
            print(f"❌ Épico {epic_id} não encontrado!")
            return None
        
        return {
            "id": epic.id,
            "title": epic.title,
            "description": epic.description,
            "tags": epic.tags or [],
            "session_id": epic.session_id
        }

def get_features_for_epic(epic_id: int) -> List[Dict[str, Any]]:
    """Busca features ativas geradas para um épico."""
    print(f"🔍 Buscando features ativas para épico ID {epic_id}...")
    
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
                    "version": feature.version,
                    "created_at": feature.created_at.isoformat() if feature.created_at else None,
                    "prompt_tokens": feature.prompt_tokens,
                    "completion_tokens": feature.completion_tokens
                })
            
            print(f"✅ Encontradas {len(features_data)} features ativas")
            return features_data
            
        except Exception as e:
            print(f"❌ Erro ao buscar features: {e}")
            return []

def get_context_chunks_for_epic(epic_id: int) -> List[Dict[str, Any]]:
    """Busca os chunks que foram realmente usados para gerar as features (os 2 mais relevantes)."""
    print(f"🔍 Buscando chunks utilizados na geração para épico {epic_id}...")
    
    with SessionLocal() as db:
        try:
            # Usar a mesma lógica de seleção de chunks que é usada na geração
            selected_chunks = get_optimal_chunks_for_features(epic_id, db)
            
            if not selected_chunks:
                print("⚠️ Nenhum chunk selecionado encontrado, buscando todos os chunks associados...")
                # Fallback: buscar todos os chunks associados
                chunks = db.query(DocumentChunk).join(
                    ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
                ).filter(
                    ArtifactChunk.artifact_id == epic_id,
                    ArtifactChunk.artifact_type == 'epic'
                ).all()
                
                chunks_data = []
                for chunk in chunks:
                    chunks_data.append({
                        "id": chunk.id,
                        "content": chunk.chunk_text_original or "",
                        "chunk_index": chunk.chunk_index,
                        "created_at": chunk.created_at.isoformat() if chunk.created_at else None
                    })
            else:
                # Converter os chunks selecionados para o formato esperado
                chunks_data = []
                
                # Buscar chunks associados ao épico para obter os IDs corretos
                associated_chunks = db.query(DocumentChunk).join(
                    ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
                ).filter(
                    ArtifactChunk.artifact_id == epic_id,
                    ArtifactChunk.artifact_type == 'epic'
                ).all()
                
                # Mapear texto para chunk correto
                chunk_text_to_chunk = {chunk.chunk_text_original: chunk for chunk in associated_chunks}
                
                for i, chunk_text in enumerate(selected_chunks):
                    chunk = chunk_text_to_chunk.get(chunk_text)
                    
                    if chunk:
                        chunks_data.append({
                            "id": chunk.id,
                            "content": chunk_text,
                            "chunk_index": chunk.chunk_index,
                            "created_at": chunk.created_at.isoformat() if chunk.created_at else None
                        })
                    else:
                        print(f"⚠️ Chunk com texto não encontrado nos chunks associados ao épico {epic_id}")
            
            print(f"✅ Encontrados {len(chunks_data)} chunks utilizados na geração")
            
            # Log dos chunks encontrados
            for i, chunk in enumerate(chunks_data, 1):
                print(f"  📄 Chunk {i}: ID {chunk['id']} (índice {chunk['chunk_index']})")
            
            return chunks_data
            
        except Exception as e:
            print(f"❌ Erro ao buscar chunks: {e}")
            return []

def analyze_features_quality(epic_data: Dict[str, Any], features: List[Dict[str, Any]], context_chunks: List[Dict[str, Any]]) -> Optional[AdvancedFeatureQualityReport]:
    """Analisa a qualidade das features geradas."""
    print(f"🔬 Analisando {len(features)} features...")
    
    try:
        analyzer = AdvancedFeatureQualityAnalyzer()
        
        # Converter chunks para lista de strings
        chunks_text = [chunk['content'] for chunk in context_chunks]
        
        # Executar análise
        quality_report = analyzer.analyze(epic_data, features, chunks_text)
        
        if quality_report:
            print("✅ Análise de qualidade concluída com sucesso!")
            return quality_report
        else:
            print("❌ Falha na análise de qualidade")
            return None
            
    except Exception as e:
        print(f"❌ Erro durante análise de qualidade: {e}")
        return None

def generate_executive_report(quality_report: AdvancedFeatureQualityReport, output_path: Path, epic_data: Dict[str, Any], num_features: int, timestamp: str):
    """Gera relatório executivo em Markdown."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(f"# Relatório Executivo - Análise de Qualidade das Features\n\n")
            f.write(f"**Épico:** {epic_data.get('title', 'N/A')}\n")
            f.write(f"**ID do Épico:** {epic_data.get('id', 'N/A')}\n")
            f.write(f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
            f.write(f"**Features Analisadas:** {num_features}\n\n")
            
            # Resumo executivo
            overall_score = quality_report.overall_score
            status = "🟢 EXCELENTE (>= 4.0)" if overall_score >= 4.0 else \
                     "🟡 BOM (>= 3.0)" if overall_score >= 3.0 else \
                     "🔴 PRECISA DE MELHORIAS (< 3.0)"
            
            f.write(f"## 📊 Resumo Executivo\n\n")
            f.write(f"**Pontuação Geral:** {overall_score:.1f}/5.0\n")
            f.write(f"**Status:** {status}\n\n")
            
            # Métricas detalhadas
            f.write(f"## 📈 Métricas Detalhadas\n\n")
            f.write(f"- **Cobertura do Escopo do Épico:** {quality_report.scores.scope_coverage:.1f}/5.0\n")
            f.write(f"- **Cobertura do Contexto dos Chunks:** {quality_report.scores.chunk_coverage:.1f}/5.0\n")
            f.write(f"- **Atomicidade e Granularidade:** {quality_report.scores.granularity:.1f}/5.0\n")
            f.write(f"- **Fidelidade ao Escopo (Zero Scope Creep):** {quality_report.scores.epic_fidelity:.1f}/5.0\n")
            f.write(f"- **Clareza e Precisão:** {quality_report.scores.clarity:.1f}/5.0\n")
            f.write(f"- **Viabilidade Técnica (Análise Cética):** {quality_report.scores.technical_feasibility:.1f}/5.0\n")
            f.write(f"- **Alinhamento de Negócio:** {quality_report.scores.business_alignment:.1f}/5.0\n\n")
            
            # Red Flags
            f.write(f"## 🚩 Red Flags (Problemas Críticos Encontrados)\n\n")
            if not any(quality_report.red_flags.__dict__.values()):
                f.write("🟢 Nenhuma Red Flag crítica foi identificada. Ótimo trabalho!\n\n")
            else:
                if quality_report.red_flags.missing_from_epic:
                    f.write("### Funcionalidades Faltantes (do Épico)\n")
                    for item in quality_report.red_flags.missing_from_epic:
                        f.write(f"- {item}\n")
                if quality_report.red_flags.missing_from_chunks:
                    f.write("\n### Informações Perdidas (dos Chunks)\n")
                    for item in quality_report.red_flags.missing_from_chunks:
                        f.write(f"- {item}\n")
                if quality_report.red_flags.redundant_features:
                    f.write("\n### Features Redundantes ou Sobrepostas\n")
                    for item in quality_report.red_flags.redundant_features:
                        f.write(f"- {item}\n")
                if quality_report.red_flags.scope_creep_issues:
                    f.write("\n### Problemas de Scope Creep\n")
                    for item in quality_report.red_flags.scope_creep_issues:
                        f.write(f"- {item}\n")
            
            # Análise detalhada por critério
            f.write(f"\n## 🔍 Análise Detalhada por Critério\n\n")
            f.write(f"### Cobertura do Escopo do Épico\n{quality_report.analysis.scope_coverage}\n\n")
            f.write(f"### Cobertura do Contexto dos Chunks\n{quality_report.analysis.chunk_coverage}\n\n")
            f.write(f"### Atomicidade e Granularidade\n{quality_report.analysis.granularity}\n\n")
            f.write(f"### Fidelidade ao Escopo\n{quality_report.analysis.epic_fidelity}\n\n")
            f.write(f"### Clareza e Precisão\n{quality_report.analysis.clarity}\n\n")
            f.write(f"### Viabilidade Técnica\n{quality_report.analysis.technical_feasibility}\n\n")
            f.write(f"### Alinhamento de Negócio\n{quality_report.analysis.business_alignment}\n\n")
            
            # Recomendações
            f.write(f"## 💡 Recomendações Estratégicas\n\n")
            if quality_report.recommendations.immediate_improvements:
                f.write("### Melhorias Imediatas\n")
                for item in quality_report.recommendations.immediate_improvements:
                    f.write(f"- {item}\n")
            if quality_report.recommendations.prompt_optimizations:
                f.write("\n### Otimizações de Prompt Sugeridas\n")
                for item in quality_report.recommendations.prompt_optimizations:
                    f.write(f"- {item}\n")
            
            f.write(f"\n---\n")
            f.write(f"*Relatório gerado automaticamente em {timestamp}*\n")
        
        print(f"📄 Relatório executivo salvo: {output_path}")
        
    except Exception as e:
        print(f"❌ Erro ao gerar relatório executivo: {e}")

def main():
    """Função principal."""
    if len(sys.argv) != 2:
        print("❌ Uso: python analyze_existing_features_quality.py <epic_id>")
        print("Exemplo: python analyze_existing_features_quality.py 410")
        sys.exit(1)
    
    try:
        epic_id = int(sys.argv[1])
    except ValueError:
        print("❌ ID do épico deve ser um número inteiro")
        sys.exit(1)
    
    print("🚀 Analisando Qualidade das Features Existentes")
    print("=" * 60)
    print(f"🎯 Analisando épico ID: {epic_id}")
    
    # 1. Buscar dados do épico
    epic_data = get_epic_data(epic_id)
    if not epic_data:
        sys.exit(1)
    
    print(f"✅ Épico encontrado: '{epic_data['title']}'")
    
    # 2. Buscar features ativas
    features = get_features_for_epic(epic_id)
    if not features:
        print("❌ Nenhuma feature ativa encontrada para análise.")
        sys.exit(1)
    
    # 3. Buscar chunks de contexto
    context_chunks = get_context_chunks_for_epic(epic_id)
    
    # 4. Analisar qualidade
    quality_report = analyze_features_quality(epic_data, features, context_chunks)
    if not quality_report:
        print("❌ Falha na análise de qualidade.")
        sys.exit(1)
    
    # 5. Gerar relatórios
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path("feature_quality_analysis_results")
    output_dir.mkdir(exist_ok=True)
    
    json_report_path = output_dir / f"existing_features_analysis_epic_{epic_id}_{timestamp}.json"
    markdown_report_path = output_dir / f"existing_features_executive_epic_{epic_id}_{timestamp}.md"
    
    # Salvar relatório JSON
    with open(json_report_path, "w", encoding="utf-8") as f:
        # Custom serializer to handle dataclasses
        def dataclass_serializer(obj):
            if hasattr(obj, '__dict__'):
                return obj.__dict__
            raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
        json.dump(quality_report, f, ensure_ascii=False, indent=2, default=dataclass_serializer)
    print(f"📄 Relatório JSON salvo: {json_report_path}")
    
    # Gerar relatório executivo
    generate_executive_report(quality_report, markdown_report_path, epic_data, len(features), timestamp)
    
    # Resumo final
    overall_score = quality_report.overall_score
    status = "🟢 EXCELENTE (>= 4.0)" if overall_score >= 4.0 else \
             "🟡 BOM (>= 3.0)" if overall_score >= 3.0 else \
             "🔴 PRECISA DE MELHORIAS (< 3.0)"
    
    print("\n" + "=" * 60)
    print("📊 RESUMO DA ANÁLISE - FEATURES EXISTENTES")
    print("=" * 60)
    print(f"Épico: {epic_data.get('title', 'N/A')}")
    print(f"Features analisadas: {len(features)}")
    print(f"Pontuação geral: {overall_score:.1f}/5.0")
    print(f"Status: {status}")
    print(f"Relatórios salvos em: {output_dir}/")
    print("✅ Análise concluída com sucesso!")

if __name__ == "__main__":
    main()
