#!/usr/bin/env python3
"""
Script para Executar a Análise de Qualidade Avançada para Épicos
================================================================

Este script orquestra a análise de qualidade para épicos recém-gerados,
avaliando tanto a fase de DETECÇÃO quanto a de ENRIQUECIMENTO,
e gera relatórios detalhados em JSON e Markdown.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Epic, DocumentChunk, ArtifactChunk, TaskType
from app.utils.epic_quality_analyzer import AdvancedEpicQualityAnalyzer, DetectionQualityReport, EnrichmentQualityReport
from sqlalchemy.orm import Session
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

# --- Funções de Busca de Dados ---

def get_latest_session_id(db: Session) -> Optional[str]:
    """Busca o session_id mais recente que tenha épicos enriquecidos."""
    latest_epic = db.query(Epic).filter(
        Epic.session_id.isnot(None),
        Epic.enrichment_status == 'enriched'
    ).order_by(Epic.created_at.desc()).first()
    return latest_epic.session_id if latest_epic else None

def get_epics_by_session(session_id: str, db: Session) -> List[Epic]:
    """Busca todos os épicos de uma sessão específica."""
    return db.query(Epic).filter(Epic.session_id == session_id).order_by(Epic.created_at).all()

def get_all_chunks_for_session(session_id: str, db: Session) -> List[DocumentChunk]:
    """Busca todos os chunks únicos associados aos épicos de uma sessão."""
    # Passo 1: Buscar os IDs distintos dos chunks para evitar o erro com o tipo JSON
    distinct_chunk_ids = db.query(DocumentChunk.id).distinct().join(
        ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
    ).join(
        Epic, ArtifactChunk.artifact_id == Epic.id
    ).filter(
        Epic.session_id == session_id,
        ArtifactChunk.artifact_type == TaskType.EPIC.value
    ).scalar_subquery()

    # Passo 2: Buscar os objetos DocumentChunk completos com base nos IDs distintos
    return db.query(DocumentChunk).filter(DocumentChunk.id.in_(distinct_chunk_ids)).all()


def get_chunks_for_epic(epic_id: int, db: Session) -> List[DocumentChunk]:
    """Busca os chunks associados a um épico específico."""
    return db.query(DocumentChunk).join(
        ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
    ).filter(
        ArtifactChunk.artifact_id == epic_id,
        ArtifactChunk.artifact_type == TaskType.EPIC.value
    ).order_by(DocumentChunk.chunk_index).all()


# --- Funções de Geração de Relatórios ---

def save_report(report: Any, report_type: str, epic_id: Optional[int], timestamp: str):
    """Salva os relatórios JSON e Markdown."""
    output_dir = Path("epic_quality_analysis_results")
    output_dir.mkdir(exist_ok=True)
    
    file_prefix = f"{report_type}"
    if epic_id:
        file_prefix += f"_epic_{epic_id}"
    
    # Salvar JSON
    json_path = output_dir / f"{file_prefix}_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        def dataclass_serializer(obj):
            if hasattr(obj, '__dict__'):
                return obj.__dict__
            return str(obj)
        json.dump(report, f, ensure_ascii=False, indent=2, default=dataclass_serializer)
    print(f"📄 Relatório JSON salvo: {json_path}")
    
    # Gerar e Salvar Markdown
    md_path = output_dir / f"{file_prefix}_{timestamp}.md"
    md_content = generate_markdown_report(report, report_type, epic_id)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"📄 Relatório Markdown salvo: {md_path}")


def generate_markdown_report(report: Any, report_type: str, epic_id: Optional[int]) -> str:
    """Gera o conteúdo de um relatório em Markdown."""
    
    title = f"Relatório de Qualidade - Detecção de Épicos"
    if report_type == "enrichment":
        title = f"Relatório de Qualidade - Enriquecimento do Épico {epic_id}"

    md = f"# {title}\n\n"
    md += f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n"
    
    # Resumo
    overall_score = report.overall_score
    status = "🟢 EXCELENTE (>= 4.0)" if overall_score >= 4.0 else \
             "🟡 BOM (>= 3.0)" if overall_score >= 3.0 else \
             "🔴 PRECISA DE MELHORIAS (< 3.0)"
    md += f"## 📊 Resumo Executivo\n\n"
    md += f"**Pontuação Geral:** {overall_score:.1f}/5.0\n"
    md += f"**Status:** {status}\n\n"

    # Scores
    md += f"## 📈 Métricas Detalhadas\n\n"
    for name, score in report.scores.items():
        md += f"- **{name.replace('_', ' ').title()}:** {score:.1f}/5.0\n"
    md += "\n"
    
    # Red Flags
    md += f"## 🚩 Red Flags (Problemas Críticos Encontrados)\n\n"
    has_flags = False
    if hasattr(report, 'red_flags') and report.red_flags:
        for name, items in report.red_flags.items():
            if items:
                has_flags = True
                md += f"### {name.replace('_', ' ').title()}\n"
                for item in items:
                    md += f"- {item}\n"
    if not has_flags:
        md += "🟢 Nenhuma Red Flag crítica foi identificada. Ótimo trabalho!\n\n"

    # Análise
    md += f"## 🔍 Análise Detalhada por Critério\n\n"
    for name, analysis in report.analysis.items():
        md += f"### {name.replace('_', ' ').title()}\n{analysis}\n\n"
        
    # Recomendações
    md += f"## 💡 Recomendações Estratégicas\n\n"
    if hasattr(report, 'recommendations') and report.recommendations:
        for name, items in report.recommendations.items():
            if items:
                md += f"### {name.replace('_', ' ').title()}\n"
                for item in items:
                    md += f"- {item}\n"
    
    return md


# --- Função Principal de Orquestração ---

def main():
    """Função principal para orquestrar a análise de qualidade."""
    print("🚀 INICIANDO ANÁLISE DE QUALIDADE AVANÇADA DOS ÉPICOS")
    print("=" * 60)
    
    analyzer = AdvancedEpicQualityAnalyzer()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    with SessionLocal() as db:
        session_id = get_latest_session_id(db)
        if not session_id:
            print("❌ Não foi possível encontrar uma sessão recente com épicos enriquecidos.")
            return

        print(f"🎯 Analisando épicos da sessão: {session_id}")
        
        # --- 1. Análise da Fase de Detecção (visão macro) ---
        print("\n--- FASE 1: ANÁLISE DE DETECÇÃO ---")
        all_session_epics = get_epics_by_session(session_id, db)
        all_session_chunks = get_all_chunks_for_session(session_id, db)
        
        if not all_session_epics:
            print("❌ Nenhum épico encontrado para a sessão. Abortando.")
            return

        document_context = "\n\n---\n\n".join([chunk.chunk_text_original for chunk in all_session_chunks])
        epics_for_detection_analysis = [{
            "title": e.title,
            "description": e.description.split("###")[0].strip() # Pega apenas a descrição inicial
        } for e in all_session_epics]
        
        detection_report = analyzer.analyze_detection_quality(document_context, epics_for_detection_analysis)
        
        if detection_report:
            save_report(detection_report, "detection", None, timestamp)
            print("✅ Análise de Detecção concluída com sucesso.")
        else:
            print("❌ Falha ao gerar o relatório de análise de detecção.")


        # --- 2. Análise da Fase de Enriquecimento (visão micro, por épico) ---
        print("\n--- FASE 2: ANÁLISE DE ENRIQUECIMENTO ---")
        for epic in all_session_epics:
            print(f"\n🔬 Analisando enriquecimento do Épico ID: {epic.id} - '{epic.title}'")
            
            # O "épico original" é a versão com a descrição inicial da detecção
            original_epic = {
                "title": epic.title,
                "description": epic.description.split("###")[0].strip()
            }
            enriched_epic = {
                "title": epic.title,
                "description": epic.description
            }
            
            epic_chunks = get_chunks_for_epic(epic.id, db)
            chunks_context = "\n\n---\n\n".join([c.chunk_text_original for c in epic_chunks])
            
            enrichment_report = analyzer.analyze_enrichment_quality(original_epic, enriched_epic, chunks_context)
            
            if enrichment_report:
                save_report(enrichment_report, "enrichment", epic.id, timestamp)
                print(f"✅ Análise de Enriquecimento para o Épico {epic.id} concluída.")
            else:
                print(f"❌ Falha ao gerar o relatório de enriquecimento para o Épico {epic.id}.")

    print("\n" + "=" * 60)
    print("✅ ANÁLISE DE QUALIDADE DOS ÉPICOS CONCLUÍDA!")

if __name__ == "__main__":
    main()
