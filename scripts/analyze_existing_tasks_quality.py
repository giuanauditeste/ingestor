#!/usr/bin/env python3
"""
Script para Análise de Qualidade de Tasks Existentes.

Este script recebe o ID de uma User Story, busca todas as Tasks ativas
associadas a ela, e utiliza o TaskQualityAnalyzer para avaliar
cada uma, gerando um relatório executivo consolidado.
"""
import sys
import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Task, UserStory, Feature
from app.utils.task_quality_analyzer import TaskQualityAnalyzer, TaskQualityReport

# --- Funções de Acesso a Dados ---

def get_user_story_data(user_story_id: int) -> Optional[Dict[str, Any]]:
    """Busca os dados de uma user story específica."""
    with SessionLocal() as db:
        user_story = db.query(UserStory).filter(UserStory.id == user_story_id, UserStory.is_active == True).first()
        if not user_story:
            print(f"❌ User Story com ID {user_story_id} não encontrada ou inativa.")
            return None
        return {
            "id": user_story.id,
            "title": user_story.title,
            "description": user_story.description,
            "priority": user_story.priority,
            "acceptance_criteria": json.loads(user_story.acceptance_criteria) if user_story.acceptance_criteria else [],
            "parent_feature_id": user_story.parent
        }

def get_feature_data(feature_id: int) -> Optional[Dict[str, Any]]:
    """Busca os dados de uma feature específica."""
    with SessionLocal() as db:
        feature = db.query(Feature).filter(Feature.id == feature_id, Feature.is_active == True).first()
        if not feature:
            print(f"❌ Feature-pai com ID {feature_id} não encontrada.")
            return None
        return {"id": feature.id, "title": feature.title, "description": feature.description}

def get_tasks_for_user_story(user_story_id: int) -> List[Dict[str, Any]]:
    """Busca todas as tasks ativas para uma user story."""
    with SessionLocal() as db:
        tasks = db.query(Task).filter(
            Task.parent == user_story_id,
            Task.parent_type == 'user_story',
            Task.is_active == True
        ).all()
        return [
            {
                "id": task.id,
                "title": task.title,
                "description": task.description,
                "estimate": task.estimate,
                "professional_direction": task.professional_direction,
            } for task in tasks
        ]

# --- Funções de Relatório ---

def generate_markdown_report(user_story_data: Dict[str, Any], feature_data: Dict[str, Any], reports: List[TaskQualityReport], overall_score: float):
    """Gera um relatório executivo em formato Markdown."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = "task_quality_analysis_results"
    os.makedirs(report_dir, exist_ok=True)
    file_path = os.path.join(report_dir, f"executive_report_user_story_{user_story_data['id']}_{timestamp}.md")

    with open(file_path, "w", encoding="utf-8") as f:
        f.write("# Relatório Executivo - Análise de Qualidade das Tasks\n\n")
        f.write(f"**User Story Analisada:** {user_story_data['title']} (ID: {user_story_data['id']})\n")
        f.write(f"**Feature-Pai:** {feature_data['title']} (ID: {feature_data['id']})\n")
        f.write(f"**Data da Análise:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
        f.write(f"**Tasks Analisadas:** {len(reports)}\n")
        f.write(f"**Pontuação Geral Média:** {overall_score:.1f}/5.0\n\n")
        f.write("## Resumo por Task\n\n")

        for i, report in enumerate(reports):
            tasks = get_tasks_for_user_story(user_story_data['id'])
            task = tasks[i]
            f.write(f"### Task {i+1}: {task['title']}\n")
            f.write(f"- **Estimativa:** {task['estimate']}\n")
            f.write(f"- **Responsável:** {task['professional_direction']}\n")
            f.write(f"- **Pontuação:** {report.overall_score:.1f}/5.0\n")
            f.write("- **Red Flags:** " + (", ".join(report.red_flags) if report.red_flags else "Nenhum") + "\n")
            f.write("- **Recomendações:** " + (", ".join(report.recommendations) if report.recommendations else "Nenhuma") + "\n\n")

    print(f"📄 Relatório executivo salvo em: {file_path}")

# --- Função Principal ---

def main(user_story_id: int):
    print("🚀 Iniciando Análise de Qualidade das Tasks Existentes")
    print("="*60)
    
    user_story_data = get_user_story_data(user_story_id)
    if not user_story_data:
        return

    feature_data = get_feature_data(user_story_data["parent_feature_id"])
    if not feature_data:
        return

    tasks = get_tasks_for_user_story(user_story_id)
    if not tasks:
        print(f"🟡 Nenhuma Task ativa encontrada para a User Story {user_story_id}.")
        return

    print(f"🔬 Analisando {len(tasks)} Tasks...")
    analyzer = TaskQualityAnalyzer()
    reports = []
    total_score = 0

    for task in tasks:
        print(f"  - Analisando Task ID: {task['id']}...")
        report = analyzer.analyze_task_quality(feature_data, user_story_data, task)
        if report:
            reports.append(report)
            total_score += report.overall_score
        else:
            print(f"  - ⚠️ Falha ao analisar a Task ID: {task['id']}")

    if not reports:
        print("❌ Nenhuma Task pôde ser analisada.")
        return

    overall_score = total_score / len(reports)
    print("\n" + "="*60)
    print("📊 RESUMO DA ANÁLISE")
    print("="*60)
    print(f"**User Story:** {user_story_data['title']}")
    print(f"**Feature-Pai:** {feature_data['title']}")
    print(f"**Pontuação Média das Tasks:** {overall_score:.1f}/5.0")
    
    generate_markdown_report(user_story_data, feature_data, reports, overall_score)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python scripts/analyze_existing_tasks_quality.py <user_story_id>")
        sys.exit(1)
    
    try:
        user_story_id_arg = int(sys.argv[1])
        main(user_story_id_arg)
    except ValueError:
        print("Erro: <user_story_id> deve ser um número inteiro.")
        sys.exit(1)
    except Exception as e:
        print(f"Ocorreu um erro inesperado: {e}")
        sys.exit(1)
