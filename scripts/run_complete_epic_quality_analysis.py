#!/usr/bin/env python3
"""
Script para Análise Completa de Qualidade do Pipeline de Épicos
===============================================================

Este script analisa TODAS as fases do pipeline de geração de épicos:
1. Fase de Detecção Bruta (épicos na tabela temporária)
2. Fase de Consolidação (transformação dos épicos brutos)
3. Fase de Enriquecimento (épicos finais)

Cada fase é analisada independentemente para identificar onde estão os problemas.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Epic, DocumentChunk, ArtifactChunk, TaskType, EpicConsolidationTemp
from app.utils.epic_quality_analyzer import AdvancedEpicQualityAnalyzer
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

def get_raw_epics_from_temp_table(session_id: str, db: Session) -> List[Dict]:
    """Busca os épicos brutos da tabela temporária (fase de detecção)."""
    temp_epics = db.query(EpicConsolidationTemp).filter(
        EpicConsolidationTemp.session_id == session_id,
        EpicConsolidationTemp.processed_at.isnot(None)  # Apenas os que foram processados
    ).all()
    
    # Agrupar por título para evitar duplicatas
    unique_epics = {}
    for temp_epic in temp_epics:
        key = temp_epic.temp_epic_title
        if key not in unique_epics:
            unique_epics[key] = {
                "title": temp_epic.temp_epic_title,
                "description": temp_epic.temp_epic_description,
                "tags": temp_epic.temp_epic_tags,
                "associated_chunk_ids": temp_epic.associated_chunk_ids,
                "created_at": temp_epic.created_at
            }
        else:
            # Se já existe, mesclar os chunk_ids
            existing_chunk_ids = set(unique_epics[key]["associated_chunk_ids"])
            new_chunk_ids = set(temp_epic.associated_chunk_ids)
            unique_epics[key]["associated_chunk_ids"] = list(existing_chunk_ids.union(new_chunk_ids))
    
    return list(unique_epics.values())

def get_final_epics(session_id: str, db: Session) -> List[Epic]:
    """Busca os épicos finais (após consolidação e enriquecimento)."""
    return db.query(Epic).filter(Epic.session_id == session_id).order_by(Epic.created_at).all()

def get_chunks_for_epic_ids(chunk_ids: List[int], db: Session) -> List[DocumentChunk]:
    """Busca os chunks baseado em uma lista de IDs."""
    return db.query(DocumentChunk).filter(DocumentChunk.id.in_(chunk_ids)).order_by(DocumentChunk.chunk_index).all()

def get_chunks_for_final_epic(epic_id: int, db: Session) -> List[DocumentChunk]:
    """Busca os chunks associados a um épico final."""
    return db.query(DocumentChunk).join(
        ArtifactChunk, DocumentChunk.id == ArtifactChunk.chunk_id
    ).filter(
        ArtifactChunk.artifact_id == epic_id,
        ArtifactChunk.artifact_type == TaskType.EPIC.value
    ).order_by(DocumentChunk.chunk_index).all()

# --- Funções de Análise Específicas ---

def analyze_detection_phase(raw_epics: List[Dict], all_chunks: List[DocumentChunk], analyzer: AdvancedEpicQualityAnalyzer) -> Dict:
    """Analisa a qualidade da fase de detecção bruta."""
    print(f"\n🔍 FASE 1: ANÁLISE DE DETECÇÃO BRUTA")
    print(f"   Épicos detectados: {len(raw_epics)}")
    
    # Preparar dados para análise
    document_context = "\n\n---\n\n".join([chunk.chunk_text_original for chunk in all_chunks])
    epics_for_analysis = [{
        "title": epic["title"],
        "description": epic["description"]
    } for epic in raw_epics]
    
    # Executar análise
    detection_report = analyzer.analyze_detection_quality(document_context, epics_for_analysis)
    
    # Adicionar informações específicas da detecção
    if detection_report:
        detection_report.raw_epics_count = len(raw_epics)
        detection_report.epics_details = raw_epics
    
    return detection_report

def analyze_consolidation_phase(raw_epics: List[Dict], final_epics: List[Epic], analyzer: AdvancedEpicQualityAnalyzer) -> Dict:
    """Analisa a qualidade da fase de consolidação."""
    print(f"\n🔍 FASE 2: ANÁLISE DE CONSOLIDAÇÃO")
    print(f"   Épicos brutos: {len(raw_epics)}")
    print(f"   Épicos finais: {len(final_epics)}")
    print(f"   Redução: {len(raw_epics) - len(final_epics)} épicos")
    
    # Análise de consolidação
    consolidation_analysis = {
        "raw_epics_count": len(raw_epics),
        "final_epics_count": len(final_epics),
        "reduction_ratio": (len(raw_epics) - len(final_epics)) / len(raw_epics) if raw_epics else 0,
        "raw_epics": raw_epics,
        "final_epics": [{
            "id": epic.id,
            "title": epic.title,
            "description": epic.description.split("###")[0].strip() if epic.description else ""
        } for epic in final_epics],
        "consolidation_quality": "GOOD" if len(final_epics) >= len(raw_epics) * 0.6 else "AGGRESSIVE",
        "potential_info_loss": len(raw_epics) - len(final_epics) > 3
    }
    
    return consolidation_analysis

def analyze_enrichment_phase(final_epics: List[Epic], db: Session, analyzer: AdvancedEpicQualityAnalyzer) -> List[Dict]:
    """Analisa a qualidade da fase de enriquecimento (por épico)."""
    print(f"\n🔍 FASE 3: ANÁLISE DE ENRIQUECIMENTO")
    print(f"   Épicos para enriquecimento: {len(final_epics)}")
    
    enrichment_reports = []
    
    for epic in final_epics:
        print(f"   Analisando épico {epic.id}: {epic.title[:50]}...")
        
        # Épico original (antes do enriquecimento)
        original_epic = {
            "title": epic.title,
            "description": epic.description.split("###")[0].strip() if epic.description else ""
        }
        
        # Épico enriquecido
        enriched_epic = {
            "title": epic.title,
            "description": epic.description
        }
        
        # Chunks associados
        epic_chunks = get_chunks_for_final_epic(epic.id, db)
        chunks_context = "\n\n---\n\n".join([c.chunk_text_original for c in epic_chunks])
        
        # Executar análise
        enrichment_report = analyzer.analyze_enrichment_quality(original_epic, enriched_epic, chunks_context)
        
        if enrichment_report:
            enrichment_report.epic_id = epic.id
            enrichment_report.epic_title = epic.title
            enrichment_reports.append(enrichment_report)
    
    return enrichment_reports

# --- Funções de Relatório ---

def save_phase_report(report: Any, phase: str, epic_id: Optional[int], timestamp: str):
    """Salva relatórios de cada fase."""
    output_dir = Path("epic_quality_analysis_results")
    output_dir.mkdir(exist_ok=True)
    
    file_prefix = f"{phase}_phase"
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
    print(f"📄 Relatório {phase} JSON salvo: {json_path}")
    
    # Gerar e Salvar Markdown
    md_path = output_dir / f"{file_prefix}_{timestamp}.md"
    md_content = generate_phase_markdown_report(report, phase, epic_id)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
    print(f"📄 Relatório {phase} Markdown salvo: {md_path}")

def generate_phase_markdown_report(report: Any, phase: str, epic_id: Optional[int]) -> str:
    """Gera relatório Markdown específico para cada fase."""
    
    if phase == "detection":
        return generate_detection_markdown(report)
    elif phase == "consolidation":
        return generate_consolidation_markdown(report)
    elif phase == "enrichment":
        return generate_enrichment_markdown(report, epic_id)
    else:
        return f"# Relatório de {phase}\n\nRelatório não implementado."

def generate_detection_markdown(report: Any) -> str:
    """Gera relatório Markdown para fase de detecção."""
    md = f"# Relatório de Qualidade - Fase de Detecção Bruta\n\n"
    md += f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n"
    
    if hasattr(report, 'raw_epics_count'):
        md += f"**Total de Épicos Detectados:** {report.raw_epics_count}\n\n"
    
    if hasattr(report, 'overall_score'):
        overall_score = report.overall_score
        status = "🟢 EXCELENTE (>= 4.0)" if overall_score >= 4.0 else \
                 "🟡 BOM (>= 3.0)" if overall_score >= 3.0 else \
                 "🔴 PRECISA DE MELHORIAS (< 3.0)"
        md += f"## 📊 Resumo Executivo\n\n"
        md += f"**Pontuação Geral:** {overall_score:.1f}/5.0\n"
        md += f"**Status:** {status}\n\n"
    
    if hasattr(report, 'scores'):
        md += f"## 📈 Métricas Detalhadas\n\n"
        for name, score in report.scores.items():
            md += f"- **{name.replace('_', ' ').title()}:** {score:.1f}/5.0\n"
        md += "\n"
    
    if hasattr(report, 'epics_details'):
        md += f"## 📋 Épicos Detectados\n\n"
        for i, epic in enumerate(report.epics_details, 1):
            md += f"### Épico {i}: {epic['title']}\n"
            md += f"**Descrição:** {epic['description'][:200]}...\n"
            md += f"**Chunks Associados:** {len(epic['associated_chunk_ids'])}\n\n"
    
    return md

def generate_consolidation_markdown(report: Dict) -> str:
    """Gera relatório Markdown para fase de consolidação."""
    md = f"# Relatório de Qualidade - Fase de Consolidação\n\n"
    md += f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n"
    
    md += f"## 📊 Resumo da Consolidação\n\n"
    md += f"**Épicos Brutos:** {report['raw_epics_count']}\n"
    md += f"**Épicos Finais:** {report['final_epics_count']}\n"
    md += f"**Redução:** {report['reduction_ratio']:.1%}\n"
    md += f"**Qualidade da Consolidação:** {report['consolidation_quality']}\n\n"
    
    if report['potential_info_loss']:
        md += f"⚠️ **ALERTA:** Possível perda de informação detectada!\n\n"
    
    md += f"## 📋 Épicos Brutos vs Finais\n\n"
    md += f"### Épicos Brutos ({report['raw_epics_count']})\n"
    for i, epic in enumerate(report['raw_epics'], 1):
        md += f"{i}. {epic['title']}\n"
    
    md += f"\n### Épicos Finais ({report['final_epics_count']})\n"
    for i, epic in enumerate(report['final_epics'], 1):
        md += f"{i}. {epic['title']}\n"
    
    return md

def generate_enrichment_markdown(report: Any, epic_id: int) -> str:
    """Gera relatório Markdown para fase de enriquecimento."""
    md = f"# Relatório de Qualidade - Fase de Enriquecimento\n\n"
    md += f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n"
    md += f"**Épico ID:** {epic_id}\n\n"
    
    if hasattr(report, 'epic_title'):
        md += f"**Título:** {report.epic_title}\n\n"
    
    if hasattr(report, 'overall_score'):
        overall_score = report.overall_score
        status = "🟢 EXCELENTE (>= 4.0)" if overall_score >= 4.0 else \
                 "🟡 BOM (>= 3.0)" if overall_score >= 3.0 else \
                 "🔴 PRECISA DE MELHORIAS (< 3.0)"
        md += f"## 📊 Resumo Executivo\n\n"
        md += f"**Pontuação Geral:** {overall_score:.1f}/5.0\n"
        md += f"**Status:** {status}\n\n"
    
    if hasattr(report, 'scores'):
        md += f"## 📈 Métricas Detalhadas\n\n"
        for name, score in report.scores.items():
            md += f"- **{name.replace('_', ' ').title()}:** {score:.1f}/5.0\n"
        md += "\n"
    
    return md

# --- Função Principal ---

def main():
    """Função principal para orquestrar a análise completa."""
    print("🚀 INICIANDO ANÁLISE COMPLETA DE QUALIDADE DO PIPELINE DE ÉPICOS")
    print("=" * 70)
    
    analyzer = AdvancedEpicQualityAnalyzer()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    with SessionLocal() as db:
        session_id = get_latest_session_id(db)
        if not session_id:
            print("❌ Não foi possível encontrar uma sessão recente com épicos enriquecidos.")
            return

        print(f"🎯 Analisando pipeline da sessão: {session_id}")
        
        # Buscar dados de todas as fases
        raw_epics = get_raw_epics_from_temp_table(session_id, db)
        final_epics = get_final_epics(session_id, db)
        
        if not raw_epics:
            print("❌ Nenhum épico bruto encontrado na tabela temporária.")
            return
            
        if not final_epics:
            print("❌ Nenhum épico final encontrado.")
            return
        
        # Buscar todos os chunks da sessão
        all_chunks = db.query(DocumentChunk).filter(
            DocumentChunk.session_id == session_id
        ).order_by(DocumentChunk.chunk_index).all()
        
        # --- FASE 1: Análise de Detecção Bruta ---
        detection_report = analyze_detection_phase(raw_epics, all_chunks, analyzer)
        if detection_report:
            save_phase_report(detection_report, "detection", None, timestamp)
        
        # --- FASE 2: Análise de Consolidação ---
        consolidation_report = analyze_consolidation_phase(raw_epics, final_epics, analyzer)
        save_phase_report(consolidation_report, "consolidation", None, timestamp)
        
        # --- FASE 3: Análise de Enriquecimento ---
        enrichment_reports = analyze_enrichment_phase(final_epics, db, analyzer)
        for report in enrichment_reports:
            save_phase_report(report, "enrichment", report.epic_id, timestamp)

    print("\n" + "=" * 70)
    print("✅ ANÁLISE COMPLETA DO PIPELINE CONCLUÍDA!")

if __name__ == "__main__":
    main()
