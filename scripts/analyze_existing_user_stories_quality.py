#!/usr/bin/env python3
"""
Script para Análise de Qualidade de User Stories Existentes.

Este script recebe o ID de uma Feature, busca todas as User Stories ativas
associadas a ela, e utiliza o UserStoryQualityAnalyzer para avaliar
cada uma, gerando um relatório executivo consolidado.
"""
import sys
import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Epic, Feature, UserStory
from app.utils.user_story_quality_analyzer import UserStoryQualityAnalyzer, UserStoryQualityReport

# --- Funções de Acesso a Dados ---

def get_feature_data(feature_id: int) -> Optional[Dict[str, Any]]:
    """Busca os dados de uma feature específica."""
    with SessionLocal() as db:
        feature = db.query(Feature).filter(Feature.id == feature_id, Feature.is_active == True).first()
        if not feature:
            print(f"❌ Feature com ID {feature_id} não encontrada ou inativa.")
            return None
        return {
            "id": feature.id,
            "title": feature.title,
            "description": feature.description,
            "parent_epic_id": feature.parent
        }

def get_epic_data(epic_id: int) -> Optional[Dict[str, Any]]:
    """Busca os dados de um épico específico."""
    with SessionLocal() as db:
        epic = db.query(Epic).filter(Epic.id == epic_id).first()
        if not epic:
            print(f"❌ Épico-pai com ID {epic_id} não encontrado.")
            return None
        return {"id": epic.id, "title": epic.title, "description": epic.description}

def get_user_stories_for_feature(feature_id: int) -> List[Dict[str, Any]]:
    """Busca todas as user stories ativas para uma feature."""
    with SessionLocal() as db:
        stories = db.query(UserStory).filter(
            UserStory.parent == feature_id,
            UserStory.parent_type == 'feature',
            UserStory.is_active == True
        ).all()
        return [
                   {
                       "id": story.id,
                       "title": story.title,
                       "description": story.description,
                       "priority": story.priority,
                       "definition_of_ready": story.dor,  # Mapear para o campo do banco
                       "acceptance_criteria": story.acceptance_criteria,
                       "definition_of_done": story.dod,   # Mapear para o campo do banco
                   } for story in stories
        ]

# --- Funções de Relatório ---

def generate_markdown_report(feature_data: Dict[str, Any], reports: List[UserStoryQualityReport], overall_score: float):
    """Gera um relatório executivo em formato Markdown."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = "user_story_quality_analysis_results"
    os.makedirs(report_dir, exist_ok=True)
    file_path = os.path.join(report_dir, f"executive_report_feature_{feature_data['id']}_{timestamp}.md")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write("# Relatório Executivo - Análise de Qualidade das User Stories\n\n")
        f.write(f"**Feature Analisada:** {feature_data['title']} (ID: {feature_data['id']})\n")
        f.write(f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
        f.write(f"**User Stories Analisadas:** {len(reports)}\n")
        f.write(f"**Pontuação Geral Média:** {overall_score:.1f}/5.0\n\n")
        f.write("## Resumo por User Story\n\n")

        for i, report in enumerate(reports):
            story = get_user_stories_for_feature(feature_data['id'])[i]
            f.write(f"### US {i+1}: {story['title']}\n")
            f.write(f"- **Pontuação:** {report.overall_score:.1f}/5.0\n")
            f.write("- **Red Flags:** " + (", ".join(report.red_flags) if report.red_flags else "Nenhum") + "\n")
            f.write("- **Recomendações:** " + (", ".join(report.recommendations) if report.recommendations else "Nenhuma") + "\n\n")

    print(f"📄 Relatório executivo salvo em: {file_path}")

# --- Função Principal ---

def main(feature_id: int):
    print("🚀 Iniciando Análise de Qualidade das User Stories Existentes")
    print("="*60)
    
    feature_data = get_feature_data(feature_id)
    if not feature_data:
        return

    epic_data = get_epic_data(feature_data["parent_epic_id"])
    if not epic_data:
        return

    user_stories = get_user_stories_for_feature(feature_id)
    if not user_stories:
        print(f"🟡 Nenhuma User Story ativa encontrada para a Feature {feature_id}.")
        return

    print(f"🔬 Analisando {len(user_stories)} User Stories...")
    analyzer = UserStoryQualityAnalyzer()
    reports = []
    total_score = 0

    for story in user_stories:
        print(f"  - Analisando US ID: {story['id']}...")
        report = analyzer.analyze_user_story_quality(epic_data, feature_data, story)
        if report:
            reports.append(report)
            total_score += report.overall_score
        else:
            print(f"  - ⚠️ Falha ao analisar a US ID: {story['id']}")

    if not reports:
        print("❌ Nenhuma User Story pôde ser analisada.")
        return

    overall_score = total_score / len(reports)
    print("\n" + "="*60)
    print("📊 RESUMO DA ANÁLISE")
    print("="*60)
    print(f"**Feature:** {feature_data['title']}")
    print(f"**Pontuação Média das User Stories:** {overall_score:.1f}/5.0")
    
    generate_markdown_report(feature_data, reports, overall_score)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python scripts/analyze_existing_user_stories_quality.py <feature_id>")
        sys.exit(1)
    
    try:
        feature_id_arg = int(sys.argv[1])
        main(feature_id_arg)
    except ValueError:
        print("Erro: <feature_id> deve ser um número inteiro.")
        sys.exit(1)
    except Exception as e:
        print(f"Ocorreu um erro inesperado: {e}")
        sys.exit(1)
