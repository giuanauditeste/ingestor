# streamlit_app/app_ui.py
import sys
import os

try:
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    print(f"STREAMLIT_APP.PY: project_root {project_root} adicionado ao sys.path.")
    print(f"STREAMLIT_APP.PY: sys.path atual: {sys.path}")
except Exception as e_sys_path:
    print(f"STREAMLIT_APP.PY: Erro ao modificar sys.path: {e_sys_path}")

import streamlit as st
from app.models import EpicEnrichmentStatus
import uuid
import httpx
import os
from dotenv import load_dotenv
import time
import json
from utils_streamlit import db_interface, celery_task_sender
from utils_streamlit import api_client # Importar o novo cliente de API
from datetime import datetime
from typing import Optional

# Adicionar import para st_autorefresh
try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:
    st_autorefresh = None

dotenv_path = os.path.join(os.path.dirname(__file__), '..', '.env.streamlit')
if not os.path.exists(dotenv_path):
    dotenv_path = os.path.join(os.path.dirname(__file__), '..', '..', '.env')
load_dotenv(dotenv_path=dotenv_path, override=True)

PREPROCESS_API_URL = os.getenv("STREAMLIT_PREPROCESS_API_URL", "http://preprocess_api:8001") 

st.set_page_config(page_title="AISYS", layout="wide")
st.title("🧪 Interface para testes de Pré-Processamento - AISYS")

# CSS customizado para colorir os títulos dos expanders
st.markdown("""
<style>
/* Estilos para títulos coloridos dos expanders */
.streamlit-expanderHeader {
    color: inherit !important;
}

/* Cores específicas para cada nível */
.epic-title {
    color: #1f77b4 !important;
    font-weight: bold !important;
}

.feature-title {
    color: #ff7f0e !important;
    font-weight: bold !important;
}

.user-story-title {
    color: #2ca02c !important;
    font-weight: bold !important;
}

.task-title {
    color: #d62728 !important;
    font-weight: bold !important;
}
</style>
""", unsafe_allow_html=True)

# --- Estado da Sessão ---
if 'request_id' not in st.session_state:
    st.session_state.request_id = str(uuid.uuid4())
if 'project_uuid' not in st.session_state:
    st.session_state.project_uuid = str(uuid.uuid4())
if 'text_input' not in st.session_state:
    st.session_state.text_input = "Cole seu texto longo aqui..."
if 'estimates' not in st.session_state:
    st.session_state.estimates = None
if 'processing_initiated_for_req_id' not in st.session_state:
    st.session_state.processing_initiated_for_req_id = None
if 'request_status_details' not in st.session_state:
    st.session_state.request_status_details = None
if 'chunk_display_data' not in st.session_state:
    st.session_state.chunk_display_data = []
if 'epic_display_data' not in st.session_state:
    st.session_state.epic_display_data = []
if 'processing_events_data' not in st.session_state:
    st.session_state.processing_events_data = []
if 'wbs_data' not in st.session_state:
    st.session_state.wbs_data = None # Para armazenar a estrutura da árvore


# --- Sidebar para Inputs ---
with st.sidebar:
    st.header("Configurações da Análise")
    team_project_id_input = st.number_input("Team Project ID (Inteiro):", min_value=1, value=1, step=1)
   
    st.text_input("Request ID (Próxima Requisição):", value=st.session_state.request_id, disabled=True)
    st.text_input("Project UUID (Próxima Requisição):", value=st.session_state.project_uuid, disabled=True)

    language_options = {"Português": "português", "Inglês": "inglês", "Espanhol": "espanhol"}
    selected_language_label = st.selectbox("Idioma do Texto:", options=list(language_options.keys()), index=0)
    st.session_state.language_code = language_options[selected_language_label]

    perform_anonymization_input = st.checkbox("Habilitar Anonimização (para esta requisição)", value=True,
                                        help="Controla se a anonimização será solicitada para esta execução.")

# --- Função para atualizar dados do processamento ---
def atualizar_dados_processamento():
    req_id = st.session_state.get('processing_initiated_for_req_id')
    if req_id:
        st.session_state.request_status_details = db_interface.get_preprocessing_request_details(req_id)
        st.session_state.processing_events_data = db_interface.get_processing_events(req_id, limit=200)
        # A atualização da WBS será mais complexa agora
        st.session_state.wbs_data = load_wbs_data(req_id=req_id)


# --- Função para carregar a estrutura WBS completa ---
def load_wbs_data(req_id: Optional[str] = None, team_project_id: Optional[int] = None):
    if req_id:
        epics = db_interface.get_epics_for_request(req_id)
    elif team_project_id:
        epics = db_interface.get_epics_by_project_id(team_project_id)
    else:
        return []

    tree = []
    for epic in epics:
        epic_node = {"data": epic, "children": []}
        features = db_interface.get_features_for_epic(epic['id'])
        for feature in features:
            feature_node = {"data": feature, "children": []}
            user_stories = db_interface.get_user_stories_for_feature(feature['id'])
            for us in user_stories:
                us_node = {"data": us, "children": []}
                tasks = db_interface.get_tasks_for_user_story(us['id'])
                us_node["children"] = [{"data": task, "children": []} for task in tasks]
                feature_node["children"].append(us_node)
            epic_node["children"].append(feature_node)
        tree.append(epic_node)
    return tree


# --- Função para checar se o processamento terminou pelo evento finalizador ---
def processamento_finalizado():
    status_details = st.session_state.get('request_status_details')
    if status_details and status_details.get('status') in ['completed', 'failed']:
                return True
    return False

# --- Sistema de Feedback Visual Melhorado ---
def get_processing_status():
    """Retorna o status atual do processamento com informações detalhadas"""
    request_id = st.session_state.get('processing_initiated_for_req_id')
    if not request_id:
        return None, "Nenhum processamento em andamento"
    
    status_details = st.session_state.get('request_status_details')
    if not status_details:
        return "pending", "Aguardando início do processamento..."
    
    status = status_details.get('status', 'unknown')
    
    status_messages = {
        'pending': "⏳ Processamento pendente...",
        'processing': "🔄 Processando documento...",
        'detecting': "🔍 Detectando épicos...",
        'enriching': "✨ Enriquecendo épicos...",
        'consolidating': "📋 Consolidando resultados...",
        'completed': "✅ Processamento concluído!",
        'failed': "❌ Processamento falhou",
        'unknown': "❓ Status desconhecido"
    }
    
    message = status_messages.get(status, f"Status: {status}")
    
    # Adicionar informações extras se disponíveis
    if status == 'processing' and 'chunks_processed' in status_details:
        chunks_total = status_details.get('chunks_total', 0)
        chunks_processed = status_details.get('chunks_processed', 0)
        message += f" ({chunks_processed}/{chunks_total} chunks)"
    
    return status, message

def is_processing_active():
    """Verifica se há processamento ativo"""
    status, _ = get_processing_status()
    return status in ['pending', 'processing', 'detecting', 'enriching', 'consolidating']

def is_processing_complete():
    """Verifica se o processamento foi concluído"""
    status, _ = get_processing_status()
    return status == 'completed'

# --- Atualização automática durante processamento ---
processando = is_processing_active()

if st.session_state.get('processing_initiated_for_req_id'):
    # Mostrar status do processamento
    status, message = get_processing_status()
    
    if processando:
        # Mostrar barra de progresso e status
        st.info(f"🔄 **Processamento em andamento:** {message}")
        
        # Barra de progresso baseada no status
        progress_values = {
            'pending': 0.1,
            'processing': 0.3,
            'detecting': 0.5,
            'enriching': 0.7,
            'consolidating': 0.9
        }
        
        progress = progress_values.get(status, 0.1)
        st.progress(progress, text=f"Progresso: {int(progress * 100)}%")
        
        # Atualização automática
        if st_autorefresh:
            st_autorefresh(interval=3000, key="timeline_autorefresh") # Reduzir intervalo para feedback mais rápido
        else:
            st.rerun = getattr(st, 'rerun', None)
            if st.rerun:
                time.sleep(3)
                st.rerun()
    
    elif is_processing_complete():
        # Processamento concluído
        st.success("✅ **Processamento concluído com sucesso!**")
        
        # Atualizar dados uma última vez
        atualizar_dados_processamento()
        
        # Limpar flag de processamento após mostrar os resultados
        if st.session_state.get('wbs_data'):
            st.session_state.processing_initiated_for_req_id = None
            st.rerun()
    
    else:
        # Processamento falhou
        st.error(f"❌ **Processamento falhou:** {message}")
        st.session_state.processing_initiated_for_req_id = None


# --- Área de Input Principal ---
st.subheader("1. Insira o Texto e Analise")
current_text_input = st.text_area("Texto para Processamento (usado apenas se o 'Team Project ID' for novo):", value=st.session_state.text_input, height=250, key="main_text_area")

col1, col2 = st.columns([3, 1])

with col1:
    # Determinar se o botão deve estar desabilitado
    button_disabled = processando or (st.session_state.get('wbs_data') is not None and not processando)
    
    # Texto do botão baseado no estado
    if processando:
        button_text = "🔄 Processando..."
    elif st.session_state.get('wbs_data'):
        button_text = "🔄 Recarregar Projeto"
    else:
        button_text = "🔍 Carregar Projeto ou Iniciar Novo Processamento"
    
    if st.button(button_text, type="primary", use_container_width=True, disabled=button_disabled):
        # Limpar estado da sessão antes de uma nova ação
        st.session_state.text_input = current_text_input
        st.session_state.wbs_data = None
        st.session_state.processing_initiated_for_req_id = None

        # Verificar se o projeto já existe
        existing_epics = db_interface.get_epics_by_project_id(team_project_id_input)

        if existing_epics:
            st.success(f"Projeto {team_project_id_input} encontrado! Carregando WBS existente.")
            st.session_state.wbs_data = load_wbs_data(team_project_id=team_project_id_input)
        
        elif not st.session_state.text_input or not st.session_state.text_input.strip():
            st.error("O Projeto não existe. Por favor, insira um texto para iniciar um novo processamento.")
        
        else:
            with st.spinner("Enviando novo texto para processamento..."):
                current_request_id = str(uuid.uuid4())
                current_project_uuid = str(uuid.uuid4())

                success_celery_send = celery_task_sender.send_detection_trigger_task(
                    request_id=current_request_id,
                    team_project_id=team_project_id_input,
                    project_uuid=current_project_uuid,
                    text=st.session_state.text_input,
                    language=st.session_state.language_code,
                    perform_anonymization=perform_anonymization_input
                )
                if success_celery_send:
                    st.session_state.processing_initiated_for_req_id = current_request_id
                    st.success(f"✅ **Processamento iniciado com sucesso!**")
                    st.info("🔄 **Aguarde o processamento automático dos resultados...**")
                    st.info("📊 **A interface será atualizada automaticamente conforme o progresso.**")
                    # Limpar IDs para a próxima requisição
                    st.session_state.request_id = str(uuid.uuid4())
                    st.session_state.project_uuid = str(uuid.uuid4())
                else:
                    st.error("❌ **Falha ao enviar task de pré-processamento para o Celery.**")
                    st.session_state.processing_initiated_for_req_id = None

with col2:
    if st.button("Limpar Tudo", use_container_width=True):
        for key in st.session_state.keys():
            del st.session_state[key]
        st.rerun()


# --- Funções de renderização da WBS ---

def render_artifact_expander(node, artifact_type, parent_type, child_type_to_generate, level=0):
    artifact = node["data"]
    children = node["children"]
    
    # Cores e Ícones diferentes para cada nível
    level_config = {
        0: {"color": "#1f77b4", "icon": "🎨", "name": "Épico"},
        1: {"color": "#ff7f0e", "icon": "✨", "name": "Feature"},
        2: {"color": "#2ca02c", "icon": "👤", "name": "User Story"},
        3: {"color": "#d62728", "icon": "🛠️", "name": "Task"},
    }
    
    config = level_config.get(level, {"color": "#9467bd", "icon": "➡️", "name": artifact_type.capitalize()})
    color = config["color"]
    icon = config["icon"]
    
    # Título simples para o expander (sem HTML)
    expander_title = f"{'—' * level} {icon} {artifact.get('title', 'Sem Título')}"
    
    with st.expander(expander_title, expanded=False):
        # Aplicar cor ao título dentro do expander
        st.markdown(f"<h4 style='color: {color}; font-weight: bold; margin-top: 0;'>{icon} {artifact.get('title', 'Sem Título')}</h4>", unsafe_allow_html=True)
        col1, col2 = st.columns([2, 1])
        with col1:
            st.markdown(f"**Descrição:**")
            st.markdown(artifact.get('description', '*Sem descrição.*'))
            
            # Campos específicos por tipo de artefato
            if artifact_type == 'feature' and 'tags' in artifact:
                st.markdown(f"**Tags:** `{artifact.get('tags')}`")
            elif artifact_type == 'user_story':
                if 'acceptance_criteria' in artifact:
                    st.markdown(f"**Critérios de Aceite:** {artifact.get('acceptance_criteria')}")
                if 'priority' in artifact:
                    st.markdown(f"**Prioridade:** {artifact.get('priority')}")
            elif artifact_type == 'task':
                if 'estimate' in artifact:
                    st.markdown(f"**Estimativa:** {artifact.get('estimate')}")
                if 'professional_direction' in artifact:
                    st.markdown(f"**Profissional Indicado:** {artifact.get('professional_direction')}")

        with col2:
            st.markdown("**Ações**")
            if child_type_to_generate:
                if not children:
                    # Desabilitar botão se estiver processando
                    button_disabled = processando
                    
                    if st.button(f"Gerar {child_type_to_generate.capitalize().replace('_', ' ')}s", 
                               key=f"gen_{artifact_type}_{artifact['id']}", 
                               use_container_width=True,
                               disabled=button_disabled):
                        with st.spinner(f"Solicitando geração de {child_type_to_generate.replace('_', ' ')}s..."):
                            api_client.generate_child_artifacts(
                                parent_id=artifact['id'],
                                parent_type=artifact_type,
                                child_type=child_type_to_generate,
                                language=st.session_state.language_code
                            )
                            st.success("✅ **Solicitação enviada com sucesso!**")
                            st.info("🔄 **A WBS será atualizada automaticamente em breve.**")
                            time.sleep(2)
                            st.rerun()
                else:
                    child_type_display = child_type_to_generate.replace('_', ' ')
                    if child_type_display == "user story":
                        child_type_display = "user stories"
                    st.info(f"✅ **Já existem {len(children)} {child_type_display}.**")

        # Renderizar filhos
        if children:
            st.markdown("---")
            # Incluir o tipo do artefato no cabeçalho "Itens Filhos"
            child_type_name = child_type_to_generate.replace('_', ' ').capitalize() if child_type_to_generate else "Artefatos"
            # Corrigir plural de user_story
            if child_type_name == "User story":
                child_type_name = "User Story"
            elif child_type_name == "User storys":
                child_type_name = "User Stories"
            # st.markdown(f"**Itens Filhos ({child_type_name}s):**")
            
            next_parent_type = artifact_type
            if artifact_type == 'epic': 
                next_child_type = 'feature'
            elif artifact_type == 'feature': 
                next_child_type = 'user_story'
            elif artifact_type == 'user_story': 
                next_child_type = 'task'
            else:
                next_child_type = None

            for child_node in children:
                if next_child_type == 'feature':
                    grandchild_type = 'user_story'
                elif next_child_type == 'user_story':
                    grandchild_type = 'task'
                else:
                    grandchild_type = None
                
                render_artifact_expander(child_node, next_child_type, next_parent_type, grandchild_type, level + 1)


# --- Seção de Resultados do Processamento ---
if st.session_state.wbs_data is not None or st.session_state.processing_initiated_for_req_id:
    st.markdown("---")
    st.subheader(f"2. Work Breakdown Structure (WBS)")

    if processando:
        # Mostrar informações detalhadas do processamento
        status, message = get_processing_status()
        st.info(f"🔄 **Processamento em andamento:** {message}")
        
        # Mostrar Request ID para referência
        request_id = st.session_state.processing_initiated_for_req_id
        st.code(f"Request ID: {request_id}", language="text")
        
        # Mostrar instruções para o usuário
        st.info("📋 **Instruções:**")
        st.markdown("""
        - ⏳ **Aguarde** o processamento automático
        - 🔄 **A página será atualizada** automaticamente a cada 3 segundos
        - 📊 **Os resultados aparecerão** assim que o processamento for concluído
        - 🚫 **Não feche** esta aba durante o processamento
        """)

    elif st.session_state.wbs_data:
        # Mostrar estatísticas dos dados carregados
        total_epics = len(st.session_state.wbs_data)
        total_features = sum(len(epic.get('children', [])) for epic in st.session_state.wbs_data)
        total_user_stories = sum(
            len(feature.get('children', [])) 
            for epic in st.session_state.wbs_data 
            for feature in epic.get('children', [])
        )
        total_tasks = sum(
            len(us.get('children', [])) 
            for epic in st.session_state.wbs_data 
            for feature in epic.get('children', [])
            for us in feature.get('children', [])
        )
        
        # Mostrar estatísticas
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Épicos", total_epics)
        with col2:
            st.metric("Features", total_features)
        with col3:
            st.metric("User Stories", total_user_stories)
        with col4:
            st.metric("Tasks", total_tasks)
        
            st.markdown("---")
        
        # Renderizar a WBS
        for epic_node in st.session_state.wbs_data:
            render_artifact_expander(epic_node, "epic", None, "feature")
    
    elif not processando:
        # Mostrar mensagem quando não há dados
        st.warning("⚠️ **Nenhum dado para exibir**")
        st.markdown("""
        **Possíveis causas:**
        - 📝 O processamento ainda não foi iniciado
        - ⏳ O processamento falhou
        - 🔄 Os dados ainda estão sendo carregados
        
        **Soluções:**
        - ✅ Verifique se inseriu um texto válido
        - 🔄 Tente recarregar o projeto
        - 📞 Entre em contato se o problema persistir
        """)
