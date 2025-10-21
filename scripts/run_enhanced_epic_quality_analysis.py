#!/usr/bin/env python3
"""
Script Aprimorado para Análise Completa de Qualidade do Pipeline de Épicos
Inclui análises detalhadas das fases 1 (Detecção), 2 (Consolidação) e 3 (Enriquecimento)
"""
import sys
import os
import json
from datetime import datetime
from typing import List, Dict, Any
from dataclasses import dataclass

# Adicionar a raiz do projeto ao sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Epic, EpicConsolidationTemp, DocumentChunk, ArtifactChunk
from app.utils.epic_quality_analyzer import AdvancedEpicQualityAnalyzer
from sqlalchemy import desc, func
from sqlalchemy.orm import Session


@dataclass
class DetectionAnalysisResult:
    """Resultado da análise de detecção"""
    total_epics: int
    overall_score: float
    metrics: Dict[str, float]
    epics: List[Dict[str, Any]]
    red_flags: List[str]
    recommendations: List[str]


@dataclass
class ConsolidationAnalysisResult:
    """Resultado da análise de consolidação"""
    raw_epics: int
    final_epics: int
    reduction_percentage: float
    quality_score: float
    quality_metrics: Dict[str, float]  # Adicionado para métricas detalhadas
    consolidation_details: List[Dict[str, Any]]
    red_flags: List[str]
    recommendations: List[str]


def get_latest_session_id(db: Session) -> str:
    """Busca o ID da sessão mais recente"""
    latest_epic = db.query(Epic).order_by(desc(Epic.id)).first()
    if not latest_epic:
        raise ValueError("Nenhum épico encontrado no banco de dados")
    return latest_epic.session_id


def get_raw_epics_from_temp_table(session_id: str, db: Session) -> List[Dict]:
    """Busca os épicos brutos da tabela temporária (fase de detecção)"""
    temp_epics = db.query(EpicConsolidationTemp).filter(
        EpicConsolidationTemp.session_id == session_id,
        EpicConsolidationTemp.processed_at.isnot(None)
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
                "associated_chunk_ids": list(set(temp_epic.associated_chunk_ids))
            }
        else:
            # Se já existe, adiciona os chunks associados
            unique_epics[key]["associated_chunk_ids"].extend(temp_epic.associated_chunk_ids)
            unique_epics[key]["associated_chunk_ids"] = list(set(unique_epics[key]["associated_chunk_ids"]))

    return list(unique_epics.values())


def get_final_epics_for_session(session_id: str, db: Session) -> List[Epic]:
    """Busca os épicos finais para uma sessão"""
    return db.query(Epic).filter(Epic.session_id == session_id).all()


def get_all_chunks_for_session(session_id: str, db: Session) -> List[DocumentChunk]:
    """Busca todos os chunks associados aos épicos de uma sessão"""
    # Primeiro busca os IDs únicos dos chunks
    chunk_ids = db.query(ArtifactChunk.chunk_id).join(Epic).filter(
        Epic.session_id == session_id
    ).distinct().all()
    
    chunk_ids = [chunk_id[0] for chunk_id in chunk_ids]
    
    # Depois busca os objetos completos
    return db.query(DocumentChunk).filter(DocumentChunk.id.in_(chunk_ids)).all()


def analyze_detection_phase(raw_epics: List[Dict], chunks: List[DocumentChunk], db: Session) -> DetectionAnalysisResult:
    """Análise detalhada da fase de detecção"""
    print("🔍 Analisando fase de detecção com análise detalhada...")
    
    # Criar contexto para análise
    context_text = "\n".join([chunk.chunk_text_original for chunk in chunks])
    
    # Análise individual de cada épico detectado
    epic_analyses = []
    total_score = 0
    
    for i, epic in enumerate(raw_epics, 1):
        print(f"   Analisando épico {i}: {epic['title'][:50]}...")
        
        # Criar objeto temporário para análise
        temp_epic = type('Epic', (), {
            'title': epic['title'],
            'description': epic['description'],
            'tags': epic.get('tags', []),
            'id': i
        })()
        
        # Analisar qualidade usando método de detecção
        analyzer = AdvancedEpicQualityAnalyzer()
        result = analyzer.analyze_detection_quality(context_text, [{
            'title': epic['title'],
            'description': epic['description'],
            'tags': epic.get('tags', [])
        }])
        
        if result:
            epic_analysis = {
                "epic_number": i,
                "title": epic['title'],
                "description": epic['description'],
                "chunks_associated": len(epic['associated_chunk_ids']),
                "quality_score": result.overall_score,
                "metrics": {
                    "identification_accuracy": result.scores.get('identification_accuracy', 3.0),
                    "association_accuracy": result.scores.get('association_accuracy', 3.0),
                    "atomicity": result.scores.get('atomicity', 3.0),
                    "redundancy": result.scores.get('redundancy', 3.0),
                    "strategic_relevance": result.scores.get('strategic_relevance', 3.0)
                },
                "red_flags": result.red_flags if hasattr(result, 'red_flags') else [],
                "recommendations": result.recommendations if hasattr(result, 'recommendations') else []
            }
            
            epic_analyses.append(epic_analysis)
            total_score += result.overall_score
        else:
            # Fallback se a análise falhar
            epic_analysis = {
                "epic_number": i,
                "title": epic['title'],
                "description": epic['description'],
                "chunks_associated": len(epic['associated_chunk_ids']),
                "quality_score": 3.0,  # Score neutro
                "metrics": {
                    "identification_accuracy": 3.0,
                    "association_accuracy": 3.0,
                    "atomicity": 3.0,
                    "redundancy": 3.0,
                    "strategic_relevance": 3.0
                },
                "red_flags": ["Análise de qualidade falhou"],
                "recommendations": ["Revisar configuração do analisador"]
            }
            
            epic_analyses.append(epic_analysis)
            total_score += 3.0
    
    # Calcular métricas gerais
    avg_score = total_score / len(raw_epics) if raw_epics else 0
    
    # Análise geral de cobertura
    total_chunks = len(chunks)
    covered_chunks = set()
    for epic in raw_epics:
        covered_chunks.update(epic['associated_chunk_ids'])
    
    coverage_percentage = (len(covered_chunks) / total_chunks * 100) if total_chunks > 0 else 0
    
    # Identificar problemas gerais
    red_flags = []
    recommendations = []
    
    if coverage_percentage < 80:
        red_flags.append(f"Cobertura de chunks baixa: {coverage_percentage:.1f}%")
        recommendations.append("Revisar prompts de detecção para melhorar associação de chunks")
    
    if avg_score < 3.0:
        red_flags.append(f"Qualidade média baixa: {avg_score:.1f}/5.0")
        recommendations.append("Melhorar instruções de atomicidade e especificidade")
    
    # Verificar redundâncias
    titles = [epic['title'] for epic in raw_epics]
    similar_titles = []
    for i, title1 in enumerate(titles):
        for j, title2 in enumerate(titles[i+1:], i+1):
            words1 = set(title1.lower().split())
            words2 = set(title2.lower().split())
            similarity = len(words1.intersection(words2)) / len(words1.union(words2))
            if similarity > 0.6:
                similar_titles.append((title1, title2))
    
    if similar_titles:
        red_flags.append(f"Possíveis redundâncias detectadas: {len(similar_titles)} pares similares")
        recommendations.append("Revisar critérios de atomicidade para evitar épicos muito similares")
    
    return DetectionAnalysisResult(
        total_epics=len(raw_epics),
        overall_score=avg_score,
        metrics={
            "identification_accuracy": sum(e["metrics"]["identification_accuracy"] for e in epic_analyses) / len(epic_analyses) if epic_analyses else 0,
            "association_accuracy": sum(e["metrics"]["association_accuracy"] for e in epic_analyses) / len(epic_analyses) if epic_analyses else 0,
            "atomicity": sum(e["metrics"]["atomicity"] for e in epic_analyses) / len(epic_analyses) if epic_analyses else 0,
            "redundancy": sum(e["metrics"]["redundancy"] for e in epic_analyses) / len(epic_analyses) if epic_analyses else 0,
            "strategic_relevance": sum(e["metrics"]["strategic_relevance"] for e in epic_analyses) / len(epic_analyses) if epic_analyses else 0,
            "chunk_coverage": coverage_percentage
        },
        epics=epic_analyses,
        red_flags=red_flags,
        recommendations=recommendations
    )


def analyze_consolidation_phase(raw_epics: List[Dict], final_epics: List[Epic], db: Session) -> ConsolidationAnalysisResult:
    """Análise detalhada da fase de consolidação focada em QUALIDADE e PRESERVAÇÃO DE INFORMAÇÕES"""
    print("🔍 Analisando fase de consolidação com análise detalhada...")
    
    raw_count = len(raw_epics)
    final_count = len(final_epics)
    reduction_percentage = ((raw_count - final_count) / raw_count * 100) if raw_count > 0 else 0
    
    # MÉTRICAS DE QUALIDADE DOS ÉPICOS RESULTANTES
    consolidation_details = []
    quality_metrics = {
        "information_preservation": 0.0,
        "title_clarity": 0.0,
        "description_completeness": 0.0,
        "scope_coherence": 0.0,
        "strategic_value": 0.0
    }
    
    red_flags = []
    recommendations = []
    
    # 1. ANÁLISE DE PRESERVAÇÃO DE INFORMAÇÕES
    raw_content_keywords = set()
    for epic in raw_epics:
        title_words = set(epic['title'].lower().split())
        desc_words = set(epic.get('description', '').lower().split())
        raw_content_keywords.update(title_words)
        raw_content_keywords.update(desc_words)
    
    final_content_keywords = set()
    for epic in final_epics:
        title_words = set(epic.title.lower().split())
        desc_words = set(epic.description.lower().split())
        final_content_keywords.update(title_words)
        final_content_keywords.update(desc_words)
    
    # Calcular preservação de informações (palavras-chave mantidas)
    preserved_keywords = raw_content_keywords.intersection(final_content_keywords)
    information_preservation = len(preserved_keywords) / len(raw_content_keywords) if raw_content_keywords else 1.0
    quality_metrics["information_preservation"] = information_preservation * 5.0
    
    if information_preservation < 0.7:
        red_flags.append(f"Perda significativa de informações: {((1-information_preservation)*100):.1f}% das palavras-chave perdidas")
        recommendations.append("Revisar consolidação para preservar mais informações dos épicos originais")
    
    # 2. ANÁLISE INDIVIDUAL DOS ÉPICOS FINAIS
    for i, final_epic in enumerate(final_epics, 1):
        # Encontrar épicos brutos relacionados por similaridade de conteúdo
        related_raw = []
        for raw_epic in raw_epics:
            # Verificar similaridade por palavras-chave
            raw_words = set(raw_epic['title'].lower().split()) | set(raw_epic.get('description', '').lower().split())
            final_words = set(final_epic.title.lower().split()) | set(final_epic.description.lower().split())
            
            if raw_words and final_words:
                similarity = len(raw_words.intersection(final_words)) / len(raw_words.union(final_words))
                if similarity > 0.2:  # Threshold de similaridade mais sensível
                    related_raw.append(raw_epic)
        
        # Avaliar qualidade do épico final
        epic_quality_score = 5.0
        
        # Verificar clareza do título
        title_clarity = 1.0
        if len(final_epic.title) < 10:
            title_clarity -= 0.3
            red_flags.append(f"Épico {i}: Título muito curto - '{final_epic.title}'")
        elif len(final_epic.title) > 100:
            title_clarity -= 0.2
            red_flags.append(f"Épico {i}: Título muito longo - '{final_epic.title}'")
        
        # Verificar completude da descrição
        desc_completeness = 1.0
        desc_lower = final_epic.description.lower()
        
        if len(final_epic.description) < 50:
            desc_completeness -= 0.4
            red_flags.append(f"Épico {i}: Descrição muito curta")
        else:
            # Verificar presença de palavras-chave específicas
            specific_keywords = ["objetivo", "funcionalidade", "requisito", "métrica", "kpi", "tecnologia", "integração", "sistema"]
            found_keywords = sum(1 for keyword in specific_keywords if keyword in desc_lower)
            
            if found_keywords < 2:
                desc_completeness -= 0.3
                red_flags.append(f"Épico {i}: Descrição não captura objetivos ou funcionalidades claramente")
            elif found_keywords < 4:
                desc_completeness -= 0.1
                red_flags.append(f"Épico {i}: Descrição poderia ser mais específica")
            
            # Verificar se descrição é muito genérica
            generic_phrases = ["desenvolvimento de", "implementação de", "criação de", "sistema para"]
            generic_count = sum(1 for phrase in generic_phrases if phrase in desc_lower)
            if generic_count > 2:
                desc_completeness -= 0.2
                red_flags.append(f"Épico {i}: Descrição muito genérica, falta especificidade")
        
        # Verificar coerência de escopo
        scope_coherence = 1.0
        if len(related_raw) == 0:
            scope_coherence -= 0.5
            red_flags.append(f"Épico {i}: Sem relação clara com épicos originais - '{final_epic.title}'")
        elif len(related_raw) > 3:
            scope_coherence -= 0.3
            red_flags.append(f"Épico {i}: Muitos épicos agrupados - pode ter perdido especificidade")
        
        epic_quality_score = (title_clarity + desc_completeness + scope_coherence) / 3 * 5.0
        
        consolidation_detail = {
            "final_epic_number": i,
            "final_title": final_epic.title,
            "related_raw_epics": len(related_raw),
            "raw_titles": [r['title'] for r in related_raw],
            "consolidation_type": "preserved" if len(related_raw) == 1 else "merged" if len(related_raw) > 1 else "new",
            "quality_assessment": "excellent" if epic_quality_score >= 4.5 else "good" if epic_quality_score >= 3.5 else "needs_improvement",
            "quality_score": epic_quality_score,
            "title_clarity": title_clarity * 5.0,
            "description_completeness": desc_completeness * 5.0,
            "scope_coherence": scope_coherence * 5.0
        }
        
        consolidation_details.append(consolidation_detail)
    
    # 3. MÉTRICAS GERAIS DE QUALIDADE (calculadas individualmente)
    if consolidation_details:
        quality_metrics["title_clarity"] = sum(d["title_clarity"] for d in consolidation_details) / len(consolidation_details)
        quality_metrics["description_completeness"] = sum(d["description_completeness"] for d in consolidation_details) / len(consolidation_details)
        quality_metrics["scope_coherence"] = sum(d["scope_coherence"] for d in consolidation_details) / len(consolidation_details)
        
        # Calcular métricas adicionais
        quality_metrics["strategic_value"] = sum(d["quality_score"] for d in consolidation_details) / len(consolidation_details)
    
    # 4. ANÁLISE DE REDUNDÂNCIAS E REDUÇÃO
    # Verificar títulos similares nos épicos finais
    final_titles = [epic.title.lower() for epic in final_epics]
    similar_titles = []
    for i, title1 in enumerate(final_titles):
        for j, title2 in enumerate(final_titles[i+1:], i+1):
            words1 = set(title1.split())
            words2 = set(title2.split())
            if words1 and words2:
                similarity = len(words1.intersection(words2)) / len(words1.union(words2))
                if similarity > 0.4:  # Títulos muito similares
                    similar_titles.append((final_epics[i].title, final_epics[j].title))
    
    if similar_titles:
        red_flags.append(f"Títulos muito similares detectados: {len(similar_titles)} pares")
        recommendations.append("Revisar consolidação para mesclar épicos com títulos similares")
    
    # Análise de redução
    if reduction_percentage > 30:
        red_flags.append(f"Redução excessiva: {reduction_percentage:.1f}% - pode ter perdido especificidade importante")
        recommendations.append("Revisar critérios de consolidação para ser menos agressivo")
    elif reduction_percentage < 5 and raw_count > 3:
        red_flags.append(f"Redução insuficiente: {reduction_percentage:.1f}% - pode ter mantido redundâncias")
        recommendations.append("Revisar critérios de consolidação para identificar mais redundâncias")
    
    # 5. VERIFICAÇÃO DE ESPECIFICIDADE MANTIDA
    avg_final_title_length = sum(len(epic.title) for epic in final_epics) / len(final_epics) if final_epics else 0
    avg_raw_title_length = sum(len(epic['title']) for epic in raw_epics) / len(raw_epics) if raw_epics else 0
    
    if avg_final_title_length < avg_raw_title_length * 0.7:
        red_flags.append("Títulos finais muito genéricos - perda significativa de especificidade")
        recommendations.append("Manter mais especificidade nos títulos consolidados")
        quality_metrics["scope_coherence"] *= 0.7
    
    # 6. CÁLCULO DO SCORE FINAL DE QUALIDADE
    overall_quality_score = sum(quality_metrics.values()) / len(quality_metrics)
    
    # Penalizar por red flags críticos
    if information_preservation < 0.6:
        overall_quality_score *= 0.5
    elif information_preservation < 0.8:
        overall_quality_score *= 0.8
    
    return ConsolidationAnalysisResult(
        raw_epics=raw_count,
        final_epics=final_count,
        reduction_percentage=reduction_percentage,
        quality_score=max(1.0, overall_quality_score),
        quality_metrics=quality_metrics,  # Passar as métricas detalhadas
        consolidation_details=consolidation_details,
        red_flags=red_flags,
        recommendations=recommendations
    )


def generate_detailed_detection_report(result: DetectionAnalysisResult, timestamp: str) -> str:
    """Gera relatório detalhado da fase de detecção"""
    report = f"""# Relatório Detalhado de Qualidade - Fase de Detecção Bruta

**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

## 📊 Resumo Executivo

**Total de Épicos Detectados:** {result.total_epics}
**Pontuação Geral:** {result.overall_score:.1f}/5.0
**Status:** {"🟢 EXCELENTE" if result.overall_score >= 4.0 else "🟡 BOM" if result.overall_score >= 3.0 else "🔴 PRECISA DE MELHORIAS"}

## 📈 Métricas Detalhadas

- **Acurácia da Identificação:** {result.metrics['identification_accuracy']:.1f}/5.0
- **Acurácia da Associação:** {result.metrics['association_accuracy']:.1f}/5.0
- **Atomicidade:** {result.metrics['atomicity']:.1f}/5.0
- **Redundância:** {result.metrics['redundancy']:.1f}/5.0
- **Relevância Estratégica:** {result.metrics['strategic_relevance']:.1f}/5.0
- **Cobertura de Chunks:** {result.metrics['chunk_coverage']:.1f}%

## 🚨 Red Flags Identificados

"""
    
    if result.red_flags:
        for flag in result.red_flags:
            report += f"- {flag}\n"
    else:
        report += "- Nenhum problema crítico identificado ✅\n"
    
    report += "\n## 💡 Recomendações de Melhoria\n\n"
    
    if result.recommendations:
        for rec in result.recommendations:
            report += f"- {rec}\n"
    else:
        report += "- Sistema funcionando adequadamente ✅\n"
    
    report += "\n## 📋 Análise Individual dos Épicos\n\n"
    
    for epic in result.epics:
        report += f"""### Épico {epic['epic_number']}: {epic['title']}

**Descrição:** {epic['description'][:200]}...

**Chunks Associados:** {epic['chunks_associated']}

**Pontuação:** {epic['quality_score']:.1f}/5.0

**Métricas:**
- Acurácia da Identificação: {epic['metrics']['identification_accuracy']:.1f}/5.0
- Acurácia da Associação: {epic['metrics']['association_accuracy']:.1f}/5.0
- Atomicidade: {epic['metrics']['atomicity']:.1f}/5.0
- Redundância: {epic['metrics']['redundancy']:.1f}/5.0
- Relevância Estratégica: {epic['metrics']['strategic_relevance']:.1f}/5.0

"""
        
        if epic['red_flags']:
            report += "**Problemas Identificados:**\n"
            for flag in epic['red_flags']:
                report += f"- {flag}\n"
        
        if epic['recommendations']:
            report += "**Recomendações:**\n"
            for rec in epic['recommendations']:
                report += f"- {rec}\n"
        
        report += "\n"
    
    return report


def generate_detailed_consolidation_report(result: ConsolidationAnalysisResult, timestamp: str) -> str:
    """Gera relatório detalhado da fase de consolidação"""
    report = f"""# Relatório Detalhado de Qualidade - Fase de Consolidação

**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}

## 📊 Resumo da Consolidação

**Épicos Brutos:** {result.raw_epics}
**Épicos Finais:** {result.final_epics}
**Redução:** {result.reduction_percentage:.1f}%
**Qualidade da Consolidação:** {result.quality_score:.1f}/5.0
**Status:** {"🟢 EXCELENTE" if result.quality_score >= 4.0 else "🟡 BOM" if result.quality_score >= 3.0 else "🔴 PRECISA DE MELHORIAS"}

## 📈 Métricas de Qualidade Detalhadas

- **Preservação de Informações:** {result.quality_metrics['information_preservation']:.1f}/5.0
- **Clareza dos Títulos:** {result.quality_metrics['title_clarity']:.1f}/5.0  
- **Completude das Descrições:** {result.quality_metrics['description_completeness']:.1f}/5.0
- **Coerência de Escopo:** {result.quality_metrics['scope_coherence']:.1f}/5.0
- **Valor Estratégico:** {result.quality_metrics['strategic_value']:.1f}/5.0

## 🚨 Red Flags Identificados

"""
    
    if result.red_flags:
        for flag in result.red_flags:
            report += f"- {flag}\n"
    else:
        report += "- Nenhum problema crítico identificado ✅\n"
    
    report += "\n## 💡 Recomendações de Melhoria\n\n"
    
    if result.recommendations:
        for rec in result.recommendations:
            report += f"- {rec}\n"
    else:
        report += "- Consolidação funcionando adequadamente ✅\n"
    
    report += "\n## 📋 Análise Detalhada da Consolidação\n\n"
    
    for detail in result.consolidation_details:
        report += f"""### Épico Final {detail['final_epic_number']}: {detail['final_title']}

**Tipo de Consolidação:** {detail['consolidation_type'].upper()}
**Épicos Brutos Relacionados:** {detail['related_raw_epics']}
**Avaliação de Qualidade:** {detail['quality_assessment'].upper()} ({detail['quality_score']:.1f}/5.0)

**Métricas Individuais:**
- **Clareza do Título:** {detail['title_clarity']:.1f}/5.0
- **Completude da Descrição:** {detail['description_completeness']:.1f}/5.0
- **Coerência de Escopo:** {detail['scope_coherence']:.1f}/5.0

"""
        
        if detail['raw_titles']:
            report += "**Épicos Brutos Originais:**\n"
            for title in detail['raw_titles']:
                report += f"- {title}\n"
        
        report += "\n"
    
    return report


def main():
    """Função principal para executar a análise completa"""
    print("🚀 INICIANDO ANÁLISE COMPLETA E DETALHADA DE QUALIDADE DO PIPELINE DE ÉPICOS")
    print("=" * 80)
    
    db = SessionLocal()
    try:
        # Buscar sessão mais recente
        session_id = get_latest_session_id(db)
        print(f"🎯 Analisando pipeline da sessão: {session_id}")
        
        # Buscar dados das três fases
        raw_epics = get_raw_epics_from_temp_table(session_id, db)
        final_epics = get_final_epics_for_session(session_id, db)
        chunks = get_all_chunks_for_session(session_id, db)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # --- FASE 1: ANÁLISE DETALHADA DE DETECÇÃO ---
        print("\n🔍 FASE 1: ANÁLISE DETALHADA DE DETECÇÃO BRUTA")
        detection_result = analyze_detection_phase(raw_epics, chunks, db)
        
        # Salvar relatório de detecção
        detection_report = generate_detailed_detection_report(detection_result, timestamp)
        detection_file = f"epic_quality_analysis_results/detection_detailed_{timestamp}.md"
        with open(detection_file, 'w', encoding='utf-8') as f:
            f.write(detection_report)
        print(f"📄 Relatório detalhado de detecção salvo: {detection_file}")
        
        # --- FASE 2: ANÁLISE DETALHADA DE CONSOLIDAÇÃO ---
        print("\n🔍 FASE 2: ANÁLISE DETALHADA DE CONSOLIDAÇÃO")
        consolidation_result = analyze_consolidation_phase(raw_epics, final_epics, db)
        
        # Salvar relatório de consolidação
        consolidation_report = generate_detailed_consolidation_report(consolidation_result, timestamp)
        consolidation_file = f"epic_quality_analysis_results/consolidation_detailed_{timestamp}.md"
        with open(consolidation_file, 'w', encoding='utf-8') as f:
            f.write(consolidation_report)
        print(f"📄 Relatório detalhado de consolidação salvo: {consolidation_file}")
        
        # --- FASE 3: ANÁLISE DE ENRIQUECIMENTO (mantém a análise atual) ---
        print("\n🔍 FASE 3: ANÁLISE DE ENRIQUECIMENTO")
        for epic in final_epics:
            if epic.enrichment_status == 'enriched':
                print(f"   Analisando épico {epic.id}: {epic.title[:50]}...")
                
                # Usar o analisador existente
                analyzer = AdvancedEpicQualityAnalyzer()
                context_text = "\n".join([chunk.chunk_text_original for chunk in chunks])
                result = analyzer.analyze_enrichment_quality({
                    'title': epic.title,
                    'description': epic.description,
                    'tags': epic.tags or []
                }, {
                    'title': epic.title,
                    'description': epic.description,
                    'tags': epic.tags or []
                }, context_text)
                
                # Salvar relatório individual
                enrichment_file = f"epic_quality_analysis_results/enrichment_detailed_epic_{epic.id}_{timestamp}.md"
                with open(enrichment_file, 'w', encoding='utf-8') as f:
                    f.write(f"# Relatório Detalhado de Qualidade - Fase de Enriquecimento\n\n")
                    f.write(f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
                    f.write(f"**Épico ID:** {epic.id}\n")
                    f.write(f"**Título:** {epic.title}\n\n")
                    
                    if result:
                        f.write(f"## 📊 Resumo Executivo\n\n")
                        f.write(f"**Pontuação Geral:** {result.overall_score:.1f}/5.0\n")
                        f.write(f"**Status:** {'🟢 EXCELENTE' if result.overall_score >= 4.0 else '🟡 BOM' if result.overall_score >= 3.0 else '🔴 PRECISA DE MELHORIAS'}\n\n")
                        
                        f.write(f"## 📈 Análise Detalhada por Critério\n\n")
                        # Adaptado para a nova estrutura de resposta
                        analysis_map = {
                            "value_add_synthesis": "Valor Agregado e Síntese",
                            "depth_specificity": "Profundidade e Especificidade",
                            "context_fidelity_completeness": "Fidelidade e Completude do Contexto",
                            "clarity_structure": "Clareza e Estrutura Acionável"
                        }
                        for metric, display_name in analysis_map.items():
                            score = result.scores.get(metric, 'N/A')
                            analysis_text = result.analysis.get(metric, "Nenhuma análise fornecida.")
                            f.write(f"### {display_name} (Nota: {score}/5.0)\n")
                            f.write(f"{analysis_text}\n\n")
                            
                        f.write(f"## 🚨 Red Flags Identificados\n\n")
                        has_red_flags = False
                        # Adaptado para a nova estrutura de red_flags
                        red_flag_map = {
                            "weak_synthesis": "Síntese Fraca",
                            "missed_critical_info": "Informações Cruciais Ignoradas",
                            "persistent_ambiguity": "Ambiguidade Persistente",
                            "real_scope_creep": "Scope Creep Real"
                        }
                        for flag_type, display_name in red_flag_map.items():
                            flags = result.red_flags.get(flag_type, [])
                            if flags:
                                has_red_flags = True
                                f.write(f"**{display_name}:**\n")
                                for flag in flags:
                                    f.write(f"- {flag}\n")
                        if not has_red_flags:
                            f.write("- Nenhum problema crítico identificado ✅\n\n")
                            
                        f.write(f"## 💡 Recomendações de Melhoria\n\n")
                        has_recommendations = False
                        # Adaptado para a nova estrutura de recomendações
                        rec_map = {
                            "synthesis_improvements": "Melhorias de Síntese",
                            "depth_improvements": "Melhorias de Profundidade",
                            "missed_info_points": "Pontos de Informação Ignorados"
                        }
                        for rec_type, display_name in rec_map.items():
                            recs = result.recommendations.get(rec_type, [])
                            if recs:
                                has_recommendations = True
                                f.write(f"**{display_name}:**\n")
                                for rec in recs:
                                    f.write(f"- {rec}\n")
                        if not has_recommendations:
                            f.write("- Nenhuma recomendação específica, o épico está bem enriquecido. ✅\n")
                    else:
                        f.write("## ⚠️ Análise de Qualidade Falhou\n\n")
                        f.write("Não foi possível gerar um relatório de qualidade para este épico.")

                print(f"📄 Relatório detalhado de enriquecimento salvo: {enrichment_file}")
        
        print("\n" + "=" * 80)
        print("✅ ANÁLISE COMPLETA E DETALHADA DO PIPELINE CONCLUÍDA!")
        print(f"📊 Resumo:")
        print(f"   - Detecção: {detection_result.total_epics} épicos, {detection_result.overall_score:.1f}/5.0")
        print(f"   - Consolidação: {consolidation_result.reduction_percentage:.1f}% redução, {consolidation_result.quality_score:.1f}/5.0")
        print(f"   - Enriquecimento: {len([e for e in final_epics if e.enrichment_status == 'enriched'])} épicos analisados")
        
    except Exception as e:
        print(f"❌ Erro durante a análise: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()
