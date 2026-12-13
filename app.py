import streamlit as st
import pandas as pd
from supabase import create_client, Client
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from solem_charts import plotly_card, bar_card
import json
import os
import random
import base64
import hashlib
from pathlib import Path
import streamlit.components.v1 as components
from solem_ui import apply_theme, shell, overview, section_intro, goal_panel
from solem_health import (training_measure_stats, training_category_stats, training_recommendation,
                          workout_fields, optional_workout_load, workout_load, format_one_decimal, now_local)
from solem_gps import gps_distance_tracker
from solem_exercise_guide import exercise_guide
from solem_account import DEFAULTS, generic_account, personal_study_topics

# --- FUNÇÕES AUXILIARES DE SEGURANÇA ---
def safe_get(val, key, default=None):
    if val is None or val == "": return default
    if isinstance(val, float) and pd.isna(val): return default
    if isinstance(val, str):
        try: val = json.loads(val)
        except: return default
    if isinstance(val, dict): return val.get(key, default)
    return default

def carregar_prompts_estudo():
    if st.session_state.get("generic_account", False):
        return DEFAULTS["prompts"].copy()
    pasta_prompts = Path(__file__).resolve().parent / "prompts"
    prompts = {}
    titulos_personalizados = {
        "cards_anki_questoes_erradas.md": "Cards Anki das questões erradas",
        "gabarito.md": "Gabarito do simulado FGV com insights",
        "gabarito_simulado_certo_errado.md": "Gabarito simulado (certo ou errado)",
        "gabarito_simulado_fgv_importacao.md": "Gabarito FGV com tempo por questão e importação",
        "prompt_simulado_VF_FGV_Dataprev.md": "Gerar simulado FGV (Certo ou Errado)",
        "simulado_fgv_padrao_banca.md": "Simular prova FGV com padrões da banca",
    }
    if not pasta_prompts.exists():
        return prompts

    arquivos = sorted(list(pasta_prompts.glob("*.md")) + list(pasta_prompts.glob("*.txt")))
    for arquivo in arquivos:
        conteudo = arquivo.read_text(encoding="utf-8").strip()
        if not conteudo:
            continue

        titulo = titulos_personalizados.get(arquivo.name)
        if not titulo:
            primeira_linha = next((linha for linha in conteudo.splitlines() if linha.strip()), arquivo.stem)
            titulo = primeira_linha.lstrip("# ").strip()
            if "—" in titulo and titulo.upper().startswith("PROMPT"):
                titulo = titulo.split("—", 1)[1].strip()
        prompts[titulo] = conteudo

    return prompts

# --- DICIONÁRIOS PRESETADOS ---
EXERCICIOS_PRESETADOS = {
    "Abdominal": ["Abdominal Levantada", "Prancha"],
    "Bíceps": ["Barra Fixa (Supinada)"],
    "Cardio": ["Bike", "Caminhada", "Corrida", "Pular Corda", "Pular Normal", "Subida Escada (Andares)"],
    "Costas": [
        "Barra Fixa (Pronada)", 
        "Puxada Alta", 
        "Remada Baixa", 
        "Remada em Pé na Polia", 
        "Remada em Pé na Polia com barra"
    ],
    "Peitoral": ["Flexão"],
    "Pernas": ["Agachamento", "Ponte de Glúteos"],
    "Rosto": ["Massagem Facial", "Mewing com borracha"],
    "Skills / Calistenia": ["Handstand (Parada de Mãos)", "L-Sit"]
}

TODOS_EXERCICIOS = [ex for lista in EXERCICIOS_PRESETADOS.values() for ex in lista]
TODOS_EXERCICIOS.sort()

ALIMENTOS_SAUDAVEIS = ["Banana", "Uva", "Maçã", "Laranja", "Melão", "Melancia", "Mirtilo", "Ovo", "Frango", "Aveia", "Whey",
                       "Pão", "Pão integral", "Ovos", "Ovos mexidos", "Iogurte", "Leite", "Queijo", "Café", "Mamão", "Cuscuz",
                       "Arroz", "Feijão", "Carne", "Purê", "Macarrão", "Salada", "Legumes", "Peixe", "Batata",
                       "Castanhas", "Cuscuz com leite", "Inhame", "Sopa", "Batata-doce", "Macaxeira"]
ALIMENTOS_SAUDAVEIS.sort()

ALIMENTOS_BESTEIROL = ["Refrigerante", "Hambúrguer", "Pizza", "Lasanha", "Churros", "Pastel", "Coxinha", "Sorvete", "Batata Frita", "Sonho de Valsa", "Snickers Original", "Biscoito Recheado", "Chocotone"]
ALIMENTOS_BESTEIROL.sort()

DISCIPLINAS_ESTUDO = [
    "Atualidades e IA", 
    "Banco de Dados (SQL/NoSQL/Big Data)", 
    "Ciência de Dados (ML/DL/PLN/Visão)", 
    "Legislação (LAI/Marco Civil/LGPD)",
    "Linguagens (Python/R/Spark/SAS)",
    "Língua Inglesa", 
    "Língua Portuguesa", 
    "Matemática e Estatística Aplicada", 
    "Raciocínio Lógico", 
    "TCC", 
    "Outro"
]
DISCIPLINAS_ESTUDO.sort()

DECKS_ANKI = [
    "Atualidades",
    "Conhecimentos Específicos",
    "Erros Simulados com IA",
    "Inglês",
    "Legislação",
    "Língua Portuguesa",
    "Raciocínio Lógico"
]

FONTES_QUESTOES = [
    "FGV",
    "Gerado por IA",
    "IA (Estilo FGV)",
    "IA (FGV adaptado C/E)",
    "CEBRASPE",
    "VUNESP",
    "FCC",
    "QConcursos / TEC",
    "V OU F",
    "Anki",
    "Outra"
]

TOPICOS_EDITAL = {
    "Matemática e Estatística Aplicada": [
        "I.1 Cálculo: funções, limites, derivadas, derivadas parciais, máximos e mínimos, integrais",
        "I.2 Álgebra linear: vetores, matrizes, produto escalar/vetorial, matriz identidade/inversa/transposta, transformações lineares, normas L1/L2, autovalores e autovetores",
        "II.1 Probabilidade: modelo, probabilidade condicional, independência, variáveis aleatórias, esperança/variância/covariância, distribuições contínuas e discretas, distribuições multidimensionais",
        "II.2 Estatística descritiva: Teorema do Limite Central, teste de hipótese e intervalo de confiança, máxima verossimilhança, inferência bayesiana, correlação de Pearson, boxplot e outliers",
    ],
    "Ciência de Dados (ML/DL/PLN/Visão)": [
        "1 Aprendizado supervisionado: regressão, classificação, métricas, overfitting/underfitting, regularização, validação cruzada, viés-variância, regressão linear/logística, árvores/random forest, SVM, K-NN",
        "2 Aprendizado não supervisionado: PCA, K-Means, mistura de Gaussianas, regras de associação",
        "3 Redes neurais artificiais: arquitetura, funções de ativação, gradiente/SGD/backpropagation, regularização L1/L2, CNN",
        "4 Machine Learning aplicado: visão computacional com CNN, classificação/detecção de imagens, noções de PLN",
        "5 ETL",
        "6 Manipulação, tratamento e visualização de dados",
        "7.1 Análise de dados (Pandas, NumPy, Jupyter, R)",
        "7.2 Aprendizado de máquina: classificação, regressão, agrupamento, redução de dimensionalidade, associação, sistemas de recomendação",
        "8 Processamento de linguagem natural (PLN)",
        "9 Visão computacional",
        "10 Deep learning",
        "11 Mineração de dados",
        "12 Ferramenta SAS",
    ],
    "Linguagens (Python/R/Spark/SAS)": [
        "1 Python e bibliotecas: NumPy, Matplotlib, Seaborn, Streamlit, Pandas, SciPy, TensorFlow, Keras, PyTorch",
        "2 R e suas bibliotecas",
        "3 Apache Hadoop e Apache Spark",
    ],
    "Banco de Dados (SQL/NoSQL/Big Data)": [
        "1 Modelagem de dados (conceitual, lógica e física)",
        "2 Abordagem relacional",
        "3 Normalização das estruturas de dados",
        "4 Integridade referencial",
        "5 Metadados",
        "6 Modelagem dimensional",
        "7 Linguagem de consulta estruturada (SQL)",
        "8 Linguagem de definição de dados (DDL)",
        "9 Linguagem de manipulação de dados (DML)",
        "10 SGBD",
        "11 Propriedades de banco de dados",
        "12 Banco de dados NoSQL",
        "13 Banco de dados em memória",
        "14 Data lakes e soluções para big data",
    ],
    "Língua Portuguesa": [
        "1 Compreensão e interpretação de textos",
        "2 Tipos e gêneros textuais",
        "3 Ortografia oficial",
        "4.1 Coesão: referenciação, substituição, repetição, conectores",
        "4.2 Emprego de tempos e modos verbais",
        "5.1 Classes de palavras",
        "5.2 Coordenação entre orações e termos",
        "5.3 Subordinação entre orações e termos",
        "5.4 Sinais de pontuação",
        "5.5 Concordância verbal e nominal",
        "5.6 Regência verbal e nominal",
        "5.7 Emprego do sinal indicativo de crase",
        "5.8 Colocação dos pronomes átonos",
        "6.1 Significação das palavras",
        "6.2 Substituição de palavras/trechos de texto",
        "6.3 Reorganização da structure de orações e períodos",
        "6.4 Reescrita de textos (gêneros e formalidade)",
    ],
    "Língua Inglesa": [
        "1 Compreensão de textos em língua inglesa e itens gramaticais relevantes",
    ],
    "Raciocínio Lógico": [
        "1 Estruturas lógicas",
        "2 Lógica de argumentação: analogias, inferências, deduções e conclusões",
        "3.1 Proposições simples e compostas",
        "3.2 Tabelas-verdade",
        "3.3 Equivalências",
        "3.4 Diagramas lógicos",
        "4 Lógica de primeira ordem",
        "5 Problemas aritméticos, geométricos e matriciais",
    ],
    "Atualidades e IA": [
        "1 Tópicos atuais: segurança, transportes, política, economia, sociedade, educação, saúde, cultura, tecnologia, energia, relações internacionais, sustentabilidade e ecologia",
        "2 IA: fundamentos, aplicações e aprendizado de máquina; modelos generativos e de linguagem",
        "2.1 Ética, governança e privacidade em IA",
    ],
    "Legislação (LAI/Marco Civil/LGPD)": [
        "1 Lei nº 12.527/2011 (LAI) — Cap. I, II, III, IV e V; Dec. nº 7.724 e nº 7.845",
        "2 Lei nº 12.737/2012 (Delitos Informáticos) — Art. 2º",
        "3 Lei nº 12.965/2014 (Marco Civil da Internet) — Cap. II Seção I e Cap. III Seções I e II",
        "4 Lei nº 13.709/2018 (LGPD) — Cap. I, II, III, IV, VII e VIII",
    ],
    "TCC": [
        "Definição do tema",
        "Revisão bibliográfica",
        "Metodologia",
        "Desenvolvimento",
        "Redação final",
        "Defesa",
    ],
    "Outro": [
        "Geral",
    ],
}

ROTA_ESTRATEGICA = [
    "Banco de Dados (SQL/NoSQL/Big Data)", 
    "Raciocínio Lógico", 
    "Ciência de Dados (ML/DL/PLN/Visão)", 
    "Legislação (LAI/Marco Civil/LGPD)",
    "Atualidades e IA", 
    "Linguagens (Python/R/Spark/SAS)", 
    "Língua Inglesa" 
]

PESOS_DISCIPLINA = {
    "Ciência de Dados (ML/DL/PLN/Visão)": 30,
    "Matemática e Estatística Aplicada": 20,
    "Banco de Dados (SQL/NoSQL/Big Data)": 15,
    "Linguagens (Python/R/Spark/SAS)": 10,
    "Língua Portuguesa": 8,
    "Raciocínio Lógico": 6,
    "Legislação (LAI/Marco Civil/LGPD)": 6,
    "Atualidades e IA": 3,
    "Língua Inglesa": 2,
}


# ==========================================
# FUNÇÃO INTELIGENTE DE RECOMENDAÇÃO (COM PESO POR TEMPO)
# ==========================================
def obter_pior_topico(df_hist, disciplina):
    todos_topicos = [t for t in TOPICOS_EDITAL.get(disciplina, ["Geral"]) if "Simulado" not in t]
    if not todos_topicos: return "Geral"
    if df_hist.empty: return todos_topicos[0]
    df_disc = df_hist[df_hist['exercicio'] == disciplina].copy()
    if df_disc.empty: return todos_topicos[0]
    
    df_disc['q_certas'] = df_disc['dados_extras'].apply(lambda x: safe_get(x, 'q_certas', 0))
    df_disc['q_erradas'] = df_disc['dados_extras'].apply(lambda x: safe_get(x, 'q_erradas', 0))
    df_disc['topicos_str'] = df_disc['dados_extras'].apply(lambda x: safe_get(x, 'topico_edital', ''))
    
    df_disc['data_sessao'] = pd.to_datetime(df_disc['data'])
    hoje = (pd.Timestamp.utcnow() - pd.Timedelta(hours=3)).normalize().tz_localize(None)
    df_disc['dias_atras'] = (hoje - df_disc['data_sessao']).dt.days
    df_disc['dias_atras'] = df_disc['dias_atras'].apply(lambda x: max(0, x))
    df_disc['peso_tempo'] = 0.5 ** (df_disc['dias_atras'] / 7.0)
    df_disc['certas_pond'] = df_disc['q_certas'] * df_disc['peso_tempo']
    df_disc['total_pond'] = (df_disc['q_certas'] + df_disc['q_erradas']) * df_disc['peso_tempo']

    registros_expandidos = []
    for _, row in df_disc.iterrows():
        topicos_lista = [t.strip() for t in row['topicos_str'].split(',')] if row['topicos_str'] else ["Geral"]
        for t in topicos_lista:
            registros_expandidos.append({
                'topico': t, 'certas_pond': row['certas_pond'], 'total_pond': row['total_pond']
            })
            
    if not registros_expandidos: return todos_topicos[0]
    df_exp = pd.DataFrame(registros_expandidos)
    stats = df_exp.groupby('topico')[['certas_pond', 'total_pond']].sum().reset_index()
    topicos_estudados = set(stats['topico'].tolist())
        
    topicos_nao_estudados = [t for t in todos_topicos if t not in topicos_estudados]
    if topicos_nao_estudados: return topicos_nao_estudados[0]
        
    stats = stats[stats['total_pond'] > 0]
    if not stats.empty:
        stats['acc'] = stats['certas_pond'] / stats['total_pond']
        stats = stats.sort_values('acc', ascending=True)
        for pior_topico in stats['topico']:
            if pior_topico in todos_topicos: return pior_topico
                
    return todos_topicos[0]


# --- CONFIGURAÇÕES DA PÁGINA ---
st.set_page_config(
    page_title="Solem · Corpo & Mente",
    page_icon=str(Path(__file__).parent / "assets" / "solem-icon.png"),
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_theme()

IS_DEMO = os.environ.get("SOLEM_DEMO") == "1"
logout_private = None
GENERIC_ACCOUNT = False
if not IS_DEMO:
    from solem_workspace_ui import require_login, logout_private
    account_client = require_login(browser=True)
    account_user = account_client.auth.get_session().user
    GENERIC_ACCOUNT = generic_account(account_user.email, account_user.created_at)
else:
    GENERIC_ACCOUNT = os.environ.get("SOLEM_DEMO_PROFILE") == "generic"
st.session_state["generic_account"] = GENERIC_ACCOUNT
from solem_journey_ui import load_journey, theme as journey_theme
PERSONAL_JOURNEY = (not GENERIC_ACCOUNT if IS_DEMO else
                    str(account_user.email or "").strip().casefold() == DEFAULTS["preserved_email"])
load_journey(PERSONAL_JOURNEY, GENERIC_ACCOUNT, IS_DEMO)
journey_theme()
if GENERIC_ACCOUNT:
    EXERCICIOS_PRESETADOS = DEFAULTS["EXERCICIOS_PRESETADOS"]
    TODOS_EXERCICIOS = sorted(ex for group in EXERCICIOS_PRESETADOS.values() for ex in group)
    TOPICOS_EDITAL = DEFAULTS["TOPICOS_EDITAL"]
    DISCIPLINAS_ESTUDO = sorted(TOPICOS_EDITAL)
    DECKS_ANKI = DEFAULTS["DECKS_ANKI"]
    FONTES_QUESTOES = DEFAULTS["FONTES_QUESTOES"]
    ROTA_ESTRATEGICA = list(TOPICOS_EDITAL)
    PESOS_DISCIPLINA = {subject: 1 for subject in DISCIPLINAS_ESTUDO}
# Keep this compatibility-critical choice in the entrypoint. Streamlit can retain
# an imported module from a previous deployment whose activity_table took a bool:
# passing an email to that function silently selected the empty private table.
ACTIVITY_TABLE = "treinos" if IS_DEMO or PERSONAL_JOURNEY else "solem_activities"

# --- BANCO DE DADOS ---
@st.cache_resource
def init_connection() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

# Demonstration is explicitly opt-in and never connects to Supabase.
if IS_DEMO:
    from demo_data import DemoClient
    supabase = DemoClient()
    st.caption("DEMONSTRAÇÃO · Dados fictícios. Alterações ficam apenas nesta sessão.")
else:
    try:
        # Always use the active user's JWT. Never query personal history anonymously.
        supabase = account_client
        active_session = account_client.auth.get_session()
        if not active_session or str(active_session.user.id) != str(account_user.id):
            raise ValueError("Sessão não corresponde ao usuário ativo.")
        supabase.postgrest.auth(active_session.access_token)
    except Exception:
        st.error("Não foi possível conectar ao banco. Verifique a configuração de conexão do app.")
        st.stop()

def fetch_data():
    rows = []
    page_size = 500
    while True:
        page = supabase.table(ACTIVITY_TABLE).select("*").order("id").range(
            len(rows), len(rows) + page_size - 1).execute().data
        rows.extend(page)
        if len(page) < page_size:
            return pd.DataFrame(rows)

PERIODOS_DASHBOARD = ["Todo o Histórico", "Hoje", "Últimos 7 Dias", "Últimos 30 Dias", "Este Ano"]


def filtrar_por_periodo(df, periodo):
    """Aplica um período somente à cópia usada por cada dashboard."""
    if df.empty:
        return df.copy()

    df_filtrado = df.copy()
    df_filtrado['data'] = pd.to_datetime(df_filtrado['data'])
    hoje = (pd.Timestamp.utcnow() - pd.Timedelta(hours=3)).normalize().tz_localize(None)

    if periodo == "Hoje":
        df_filtrado = df_filtrado[df_filtrado['data'] == hoje]
    elif periodo == "Últimos 7 Dias":
        df_filtrado = df_filtrado[df_filtrado['data'] >= (hoje - pd.Timedelta(days=7))]
    elif periodo == "Últimos 30 Dias":
        df_filtrado = df_filtrado[df_filtrado['data'] >= (hoje - pd.Timedelta(days=30))]
    elif periodo == "Este Ano":
        df_filtrado = df_filtrado[df_filtrado['data'].dt.year == hoje.year]

    return df_filtrado


def extrair_json_importacao_simulado(texto):
    """Extrai o JSON mesmo quando ele vier acompanhado do relatório do ChatGPT."""
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Cole o bloco de importação gerado pelo ChatGPT.")

    marcador_inicio = "SOLEM_IMPORT_START"
    marcador_fim = "SOLEM_IMPORT_END"
    trecho = texto.strip()

    if marcador_inicio in trecho and marcador_fim in trecho:
        trecho = trecho.split(marcador_inicio, 1)[1].split(marcador_fim, 1)[0]

    inicio_json = trecho.find("{")
    fim_json = trecho.rfind("}")
    if inicio_json < 0 or fim_json <= inicio_json:
        raise ValueError("Não encontrei um objeto JSON válido entre os marcadores SOLEM_IMPORT_START e SOLEM_IMPORT_END.")

    try:
        payload = json.loads(trecho[inicio_json:fim_json + 1])
    except json.JSONDecodeError as erro:
        raise ValueError(f"O JSON possui um erro na linha {erro.lineno}, coluna {erro.colno}: {erro.msg}.") from erro

    if not isinstance(payload, dict):
        raise ValueError("O conteúdo de importação precisa ser um objeto JSON.")
    return payload


def converter_tempo_para_segundos(valor):
    """Aceita segundos numéricos ou textos mm:ss/hh:mm:ss."""
    if isinstance(valor, bool) or valor is None:
        raise ValueError("tempo ausente")
    if isinstance(valor, (int, float)):
        segundos = int(round(float(valor)))
    elif isinstance(valor, str):
        partes = valor.strip().split(":")
        if len(partes) not in (2, 3) or not all(parte.strip().isdigit() for parte in partes):
            raise ValueError("use segundos inteiros ou mm:ss")
        numeros = [int(parte) for parte in partes]
        if len(numeros) == 2:
            minutos, segundos_restantes = numeros
            if segundos_restantes > 59:
                raise ValueError("os segundos devem ficar entre 00 e 59")
            segundos = minutos * 60 + segundos_restantes
        else:
            horas, minutos, segundos_restantes = numeros
            if minutos > 59 or segundos_restantes > 59:
                raise ValueError("use hh:mm:ss com minutos e segundos entre 00 e 59")
            segundos = horas * 3600 + minutos * 60 + segundos_restantes
    else:
        raise ValueError("formato de tempo inválido")

    if segundos < 0 or segundos > 24 * 60 * 60:
        raise ValueError("o tempo precisa ficar entre 0 e 24 horas")
    return segundos


def formatar_segundos(segundos):
    segundos = max(0, int(segundos))
    horas, resto = divmod(segundos, 3600)
    minutos, segundos_restantes = divmod(resto, 60)
    if horas:
        return f"{horas:02d}:{minutos:02d}:{segundos_restantes:02d}"
    return f"{minutos:02d}:{segundos_restantes:02d}"


def preparar_importacao_simulado(payload):
    """Valida o payload e o converte em registros compatíveis com a tabela treinos."""
    erros = []
    avisos = []

    schema = payload.get("schema")
    schemas_aceitos = {"solem_simulado_v1", "solem_simulado_ce_v1"}
    if schema not in schemas_aceitos:
        erros.append("O campo schema precisa ser 'solem_simulado_v1' ou 'solem_simulado_ce_v1'.")
    fonte_importacao = ("Gerado por IA" if globals().get("GENERIC_ACCOUNT", False) else ("IA (FGV adaptado C/E)" if schema == "solem_simulado_ce_v1" else "IA (Estilo FGV)"))

    simulado_id = str(payload.get("simulado_id", "")).strip()
    if not simulado_id:
        erros.append("Informe um simulado_id único.")
    elif len(simulado_id) > 100:
        erros.append("O simulado_id deve ter no máximo 100 caracteres.")

    data_simulado = None
    valor_data = str(payload.get("data", "")).strip()
    for formato_data in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            data_simulado = datetime.strptime(valor_data, formato_data).date().isoformat()
            break
        except ValueError:
            continue
    if data_simulado is None:
        erros.append("A data do simulado é inválida. Use AAAA-MM-DD.")

    questoes_recebidas = payload.get("questoes")
    if not isinstance(questoes_recebidas, list) or not questoes_recebidas:
        erros.append("O campo questoes precisa conter uma lista não vazia.")
        questoes_recebidas = []
    elif len(questoes_recebidas) > 500:
        erros.append("A importação aceita no máximo 500 questões por simulado.")

    questoes_normalizadas = []
    numeros_encontrados = set()
    topicos_nao_padronizados = set()
    tempos_ausentes = 0

    for indice, questao in enumerate(questoes_recebidas, start=1):
        prefixo = f"Questão da posição {indice}"
        if not isinstance(questao, dict):
            erros.append(f"{prefixo}: o item precisa ser um objeto.")
            continue

        try:
            numero = int(questao.get("numero"))
            if numero <= 0:
                raise ValueError
        except (TypeError, ValueError):
            erros.append(f"{prefixo}: número inválido.")
            continue

        if numero in numeros_encontrados:
            erros.append(f"Questão {numero}: número repetido.")
            continue
        numeros_encontrados.add(numero)

        disciplina = str(questao.get("disciplina", "")).strip()
        if disciplina not in DISCIPLINAS_ESTUDO:
            erros.append(f"Questão {numero}: disciplina '{disciplina or 'vazia'}' não reconhecida.")

        topico = str(questao.get("topico_edital", "")).strip()
        if not topico or topico.lower() in {"geral", "simulado / visão geral", "simulado/visão geral", "diversos"}:
            erros.append(f"Questão {numero}: informe um tópico específico do edital.")
        elif len(topico) > 500:
            erros.append(f"Questão {numero}: o tópico ultrapassa 500 caracteres.")
        elif disciplina in TOPICOS_EDITAL and topico not in TOPICOS_EDITAL.get(disciplina, []):
            topicos_nao_padronizados.add(f"{disciplina}: {topico}")

        resultado = str(questao.get("resultado", "")).strip().lower()
        mapa_resultados = {
            "correta": "correta", "correto": "correta", "certo": "correta", "acerto": "correta",
            "errada": "errada", "errado": "errada", "erro": "errada",
            "anulada": "anulada", "anulado": "anulada"
        }
        resultado = mapa_resultados.get(resultado)
        if not resultado:
            erros.append(f"Questão {numero}: resultado deve ser 'correta', 'errada' ou 'anulada'.")

        try:
            tempo_segundos = converter_tempo_para_segundos(questao.get("tempo_segundos"))
        except ValueError as erro_tempo:
            erros.append(f"Questão {numero}: tempo inválido ({erro_tempo}).")
            tempo_segundos = 0

        tempo_informado = questao.get("tempo_informado", True) is not False
        if not tempo_informado:
            tempos_ausentes += 1

        confianca = questao.get("confianca")
        if confianca not in (None, ""):
            try:
                confianca = int(confianca)
                if confianca not in (1, 2, 3):
                    raise ValueError
            except (TypeError, ValueError):
                erros.append(f"Questão {numero}: confiança deve ser 1, 2 ou 3.")
                confianca = None
        else:
            confianca = None

        questoes_normalizadas.append({
            "numero": numero,
            "disciplina": disciplina,
            "topico_edital": topico,
            "resultado": resultado,
            "tempo_segundos": tempo_segundos,
            "tempo_informado": tempo_informado,
            "confianca": confianca,
            "resposta_usuario": str(questao.get("resposta_usuario", "")).strip().upper(),
            "gabarito": str(questao.get("gabarito", "")).strip().upper(),
            "marcacao": str(questao.get("marcacao", "")).strip(),
            "tipo_erro": questao.get("tipo_erro")
        })

    if erros:
        return {"erros": erros, "avisos": avisos, "registros": [], "preview": pd.DataFrame()}

    if len(questoes_normalizadas) != 70:
        avisos.append(f"O arquivo contém {len(questoes_normalizadas)} questões, não 70. A importação parcial continua permitida.")
    if tempos_ausentes:
        avisos.append(f"{tempos_ausentes} questão(ões) estão sem tempo medido e serão registradas com zero segundo.")
    if topicos_nao_padronizados:
        avisos.append(
            f"{len(topicos_nao_padronizados)} tópico(s) não coincidem literalmente com a lista atual do edital. "
            "Confira-os na prévia; eles serão preservados como o ChatGPT informou."
        )

    grupos = {}
    for questao in questoes_normalizadas:
        chave = (questao["disciplina"], questao["topico_edital"])
        if chave not in grupos:
            grupos[chave] = {
                "disciplina": questao["disciplina"],
                "topico_edital": questao["topico_edital"],
                "q_certas": 0,
                "q_erradas": 0,
                "q_anuladas": 0,
                "tempo_segundos": 0,
                "tempo_exato": True,
                "questoes": []
            }
        grupo = grupos[chave]
        grupo["q_certas"] += int(questao["resultado"] == "correta")
        grupo["q_erradas"] += int(questao["resultado"] == "errada")
        grupo["q_anuladas"] += int(questao["resultado"] == "anulada")
        grupo["tempo_segundos"] += questao["tempo_segundos"]
        grupo["tempo_exato"] = grupo["tempo_exato"] and questao["tempo_informado"]
        grupo["questoes"].append({
            "numero": questao["numero"],
            "resultado": questao["resultado"],
            "tempo_segundos": questao["tempo_segundos"],
            "tempo_informado": questao["tempo_informado"],
            "confianca": questao["confianca"],
            "resposta_usuario": questao["resposta_usuario"],
            "gabarito": questao["gabarito"],
            "marcacao": questao["marcacao"],
            "tipo_erro": questao["tipo_erro"]
        })

    grupos_lista = list(grupos.values())
    minutos_totais = int(round(sum(grupo["tempo_segundos"] for grupo in grupos_lista) / 60))
    for grupo in grupos_lista:
        grupo["duracao_min"] = grupo["tempo_segundos"] // 60
        grupo["resto_segundos"] = grupo["tempo_segundos"] % 60

    minutos_a_distribuir = minutos_totais - sum(grupo["duracao_min"] for grupo in grupos_lista)
    for grupo in sorted(grupos_lista, key=lambda item: item["resto_segundos"], reverse=True)[:minutos_a_distribuir]:
        grupo["duracao_min"] += 1

    importacao_id = f"solem:{simulado_id.casefold()}"
    horario_base = (datetime.utcnow() - timedelta(hours=3)).strftime("%H:%M:%S")
    registros = []
    preview = []

    for grupo in grupos_lista:
        total_questoes = grupo["q_certas"] + grupo["q_erradas"]
        numeros = sorted(item["numero"] for item in grupo["questoes"])
        extras = {
            "topico_edital": grupo["topico_edital"],
            "q_certas": grupo["q_certas"],
            "q_erradas": grupo["q_erradas"],
            "q_anuladas": grupo["q_anuladas"],
            "tempo_video": 0,
            "fonte_questoes": fonte_importacao,
            "origem_importacao": "simulado_json",
            "simulado_id": simulado_id,
            "importacao_id": importacao_id,
            "tempo_segundos_exato": grupo["tempo_segundos"],
            "tempo_estimado": not grupo["tempo_exato"],
            "questoes_numeros": numeros,
            "detalhes_questoes": grupo["questoes"]
        }
        registros.append({
            "data": data_simulado,
            "horario": horario_base,
            "grupo_muscular": "Estudos",
            "exercicio": grupo["disciplina"],
            "series": 0,
            "repeticoes": total_questoes,
            "carga_kg": 0.0,
            "descanso_seg": 0,
            "duracao_min": int(grupo["duracao_min"]),
            "distancia_km": 0.0,
            "alimentacao_saudavel": "",
            "alimentacao_besteirol": "",
            "peso_corporal": 0.0,
            "dados_extras": extras
        })
        preview.append({
            "Disciplina": grupo["disciplina"],
            "Tópico do edital": grupo["topico_edital"],
            "Questões": ", ".join(str(numero) for numero in numeros),
            "Corretas": grupo["q_certas"],
            "Erradas": grupo["q_erradas"],
            "Anuladas": grupo["q_anuladas"],
            "Tempo exato": formatar_segundos(grupo["tempo_segundos"]),
            "Medição": "Exata" if grupo["tempo_exato"] else "Incompleta"
        })

    return {
        "erros": [],
        "avisos": avisos,
        "registros": registros,
        "preview": pd.DataFrame(preview),
        "simulado_id": simulado_id,
        "importacao_id": importacao_id,
        "total_questoes": len(questoes_normalizadas),
        "total_certas": sum(item["resultado"] == "correta" for item in questoes_normalizadas),
        "total_erradas": sum(item["resultado"] == "errada" for item in questoes_normalizadas),
        "total_anuladas": sum(item["resultado"] == "anulada" for item in questoes_normalizadas),
        "tempo_total_segundos": sum(item["tempo_segundos"] for item in questoes_normalizadas)
    }


def simulado_ja_importado(df, importacao_id):
    if df.empty or "dados_extras" not in df.columns:
        return False
    return any(
        safe_get(extras, "importacao_id", "") == importacao_id
        for extras in df["dados_extras"]
    )


try:
    with st.spinner("Preparando seu espaço de evolução…"):
        df_raw = fetch_data()
except Exception:
    st.error("Não foi possível carregar seu histórico. Tente novamente em instantes.")
    if st.button("Tentar novamente"):
        st.rerun()
    st.stop()

if not IS_DEMO and PERSONAL_JOURNEY and df_raw.empty:
    # The preserved account has existing history: an empty RLS response is not
    # evidence it was deleted. Never present a misleading reset dashboard.
    st.error("Seu histórico principal não foi carregado. Isso não significa que os registros foram apagados. Saia e entre novamente para renovar o acesso.")
    st.button("Sair e renovar acesso", on_click=logout_private, key="history_renew_login")
    st.stop()

if not df_raw.empty:
    df_raw['data'] = pd.to_datetime(df_raw['data'])
if GENERIC_ACCOUNT:
    TOPICOS_EDITAL = personal_study_topics(TOPICOS_EDITAL, df_raw.to_dict("records"))
    DISCIPLINAS_ESTUDO = sorted(TOPICOS_EDITAL)

if not df_raw.empty:
    df_treinos = df_raw[~df_raw['grupo_muscular'].isin(['Nutrição', 'Métricas', 'Estudos'])].copy()
    df_dieta = df_raw[df_raw['grupo_muscular'] == 'Nutrição'].copy()
    df_estudos = df_raw[(df_raw['grupo_muscular'] == 'Estudos') & ~df_raw['dados_extras'].apply(lambda x: safe_get(x, 'language_schema') == 1)].copy()
else:
    df_treinos = pd.DataFrame()
    df_dieta = pd.DataFrame()
    df_estudos = pd.DataFrame()

# --- INTERFACE MAIN ---
pagina, progresso = shell(df_raw, on_logout=logout_private)
from solem_navigation_ui import module_section
pagina = module_section(pagina)

if pagina == "Idiomas":
    from solem_languages_ui import language_page
    language_page(df_raw.to_dict("records"), supabase, ACTIVITY_TABLE)

if pagina == "Publicações":
    from solem_journey_ui import creator_page
    creator_page()

if pagina == "Ideias e roteiros":
    from solem_scripts_ui import scripts_page
    scripts_page(demo=IS_DEMO)

if pagina == "Metas e aparência":
    from solem_journey_ui import settings_page
    settings_page()

if pagina == "Anotações":
    from solem_notes_library import notes_page
    notes_page()

if pagina in ("Resumos", "PDFs", "Mapas mentais", "Cronograma", "Financeiro"):
    from solem_workspace_ui import workspace_page
    workspace_page(pagina)

if pagina == "Visão geral":
    from solem_health_private import list_entries
    try:
        overview_health_entries = list_entries(st.session_state.get("private_client"), demo=IS_DEMO)
    except Exception:
        overview_health_entries = None
    # Keep the imported UI's two-argument interface stable during Streamlit
    # Cloud hot reloads, which can retain an older module in sys.modules.
    st.session_state["overview_health_entries"] = overview_health_entries
    overview(progresso, df_raw.to_dict("records"))
    from solem_ranks_ui import rank_panel
    with st.expander("Meu elo físico" if GENERIC_ACCOUNT else "Elos de treino e estudo · seu histórico preservado", expanded=False):
        rank_panel(df_raw.to_dict("records"), TOPICOS_EDITAL, progresso['today'])

if pagina == "Saúde":
    from solem_health_ui import health_page
    health_page(st.session_state.get("private_client"), ALIMENTOS_SAUDAVEIS, ALIMENTOS_BESTEIROL, demo=IS_DEMO)

# ==========================================
# ABA 1: REGISTRO DE TREINO 
# ==========================================
if pagina in ("Treino", "Evolução física", "Configurações"):
    import solem_workout_timing as timing

if pagina == "Treino":
    from solem_experience_ui import workout_media
    workout_media()
    # Apply a Check-up destination on the receiving screen, before either
    # widget is created. Consume it once so manual selections remain editable.
    checkup_exercise = st.session_state.pop("checkup_workout_request", None)
    if checkup_exercise in TODOS_EXERCICIOS:
        st.session_state["treino_formato"] = "🏋️ Exercício Isolado (Convencional)"
        st.session_state["treino_exercicio"] = checkup_exercise
    section_intro('CORPO EM MOVIMENTO', 'Seu treino começa aqui.', 'Registre o que você fez e acompanhe sua evolução, uma sessão por vez.')
    st.info(training_recommendation(df_raw.to_dict("records"), now_local().date())["message"] +
            " É uma sugestão baseada apenas no histórico, não um plano clínico ou prescrição.")
    modo_insercao = st.radio("Selecione o formato do treino:", ["🏋️ Exercício Isolado (Convencional)", "🔥 Circuito AMRAP 20' (5 Barras / 10 Flexões / 15 Agachamentos)"], horizontal=True, key="treino_formato")
    if modo_insercao == "🏋️ Exercício Isolado (Convencional)":
        exercicios_disponiveis = sorted(set(TODOS_EXERCICIOS) | set(df_treinos.get("exercicio", pd.Series(dtype=str)).dropna()))
        from solem_voice_ui import voice_input
        spoken = voice_input('workout', 'workout_voice', exercises=exercicios_disponiveis,
                             current=st.session_state.get('treino_exercicio', exercicios_disponiveis[0]), fields=workout_fields)
        if spoken:
            selected = spoken['exercise']
            st.session_state['treino_exercicio'] = selected
            if st.session_state.get('treino_exercicio_anterior') != selected:
                st.session_state['treino_distancia'] = 0.0
            st.session_state['treino_exercicio_anterior'] = selected
            for field, value in spoken['values'].items():
                target = 'treino_distancia' if field == 'distancia_km' else f'treino_{field}_{selected}'
                st.session_state[target] = value
            if 'carga_kg' in spoken['values'] and optional_workout_load(selected):
                st.session_state[f'treino_tipo_carga_{selected}'] = "Com peso" if spoken['values']['carga_kg'] > 0 else "Normal (sem peso extra)"
            if 'duracao_min' in spoken['values']:
                if selected == 'Subida Escada (Andares)': st.session_state[f'treino_duracao_seg_{selected}'] = 0
                st.session_state.pop(f'treino_tempo_medido_{selected}', None)
        exercicio_input = st.selectbox("Exercício", exercicios_disponiveis, key="treino_exercicio")
        exercise_guide(exercicio_input)
        if st.session_state.get("treino_exercicio_anterior") != exercicio_input:
            st.session_state["treino_exercicio_anterior"] = exercicio_input
            st.session_state["treino_distancia"] = 0.0
        stats = training_measure_stats(df_raw.to_dict("records"), exercicio_input)
        if stats:
            unit = stats["unit"]
            fmt = (lambda value: f"{value:.2f} {unit}") if unit == "km" else (lambda value: f"{value:g} {unit}")
            a, b, c = st.columns(3)
            a.metric("Último treino", fmt(stats["last"]), help=str(stats["last_day"]))
            b.metric("Recorde registrado", fmt(stats["record"]), help="Maior valor em um registro deste exercício.")
            c.metric("Média por dia treinado", f"{format_one_decimal(stats['average_per_day'])} {unit}", help=f"{stats['days']} dias com este exercício.")
            group = next((g for g, items in EXERCICIOS_PRESETADOS.items() if exercicio_input in items), "Outro")
            category_stats = training_category_stats(df_raw.to_dict("records"), group)
            if category_stats and unit == "rep":
                st.caption(f"Categoria {group}: {category_stats['days']} dias · média {category_stats['average_reps_per_day']:.1f} rep por dia treinado. Progrida apenas quando a técnica e a recuperação permitirem.")
        else:
            st.caption("Ainda não há histórico deste exercício.")
        fields = workout_fields(exercicio_input)
        if exercicio_input in ("Caminhada", "Corrida"):
            gps_result = gps_distance_tracker(key=f"gps_treino_{exercicio_input}")
            timing.apply_timing_event(st.session_state, exercicio_input, fields, gps_result, "gps")
        st.markdown("#### Medir tempos")
        rest_key = f"treino_descanso_seg_{exercicio_input}"
        has_rest = "descanso_seg" in fields
        rest_seconds = st.session_state.get(rest_key, 60)
        if has_rest:
            rest_column, clock_column = st.columns([1, 3])
        else:
            clock_column = st.container()
        with clock_column:
            # The clock is optional. Keep manual entry usable during a component update.
            try:
                from solem_workout_timer import workout_timer
            except (ImportError, FileNotFoundError):
                import logging
                logging.getLogger(__name__).exception("Falha ao carregar o temporizador de treino")
                st.warning("Temporizador indisponível. Você pode preencher o treino manualmente ou recarregar a página.")
                clock_event = None
            else:
                clock_event = workout_timer(exercicio_input, rest_seconds,
                                            "duracao_min" in fields or "isometria_segundos" in fields, has_rest)
        clock_applied = timing.apply_timing_event(st.session_state, exercicio_input, fields, clock_event, "timer")
        if clock_applied and clock_event.get("event") == "configure":
            st.rerun()  # Render the component with the newly synchronized rest value.
        if has_rest:
            with rest_column:
                rest_seconds = st.number_input("Descanso entre séries (seg)", min_value=0,
                                               max_value=86400, value=60, step=15, key=rest_key)
                st.caption("Este valor configura o temporizador ao lado. Você inicia cada intervalo quando quiser.")
        measured_time = st.session_state.get(f"treino_tempo_medido_{exercicio_input}")
        if measured_time and exercicio_input != "Subida Escada (Andares)":
            st.caption(f"Tempo medido: {measured_time['seconds'] // 60} min {measured_time['seconds'] % 60:02d} s. "
                       "O campo em minutos é arredondado para cima; os segundos exatos são preservados ao salvar sem alterar a duração.")
        with_weight = True
        if optional_workout_load(exercicio_input):
            with_weight = st.radio("Peso no exercício", ["Normal (sem peso extra)", "Com peso"],
                                   horizontal=True, key=f"treino_tipo_carga_{exercicio_input}") == "Com peso"
            if with_weight:
                st.caption("Informe somente a carga adicionada, em kg. Não inclua seu peso corporal.")
        with st.form("registro_treino", clear_on_submit=True):
            st.markdown("<h3 style='margin-bottom: 20px; color: #83DCFF;'>Registrar atividade</h3>", unsafe_allow_html=True)
            c_top1, c_top2, c_top3 = st.columns([2, 1, 1])
            with c_top1: data_treino = st.date_input("Data do Treino", value=(datetime.utcnow() - timedelta(hours=3)).date())
            agora = datetime.utcnow() - timedelta(hours=3)
            with c_top2: hora = st.selectbox("Hora", [f"{i:02d}" for i in range(24)], index=agora.hour)
            with c_top3: minuto = st.selectbox("Min.", [f"{i:02d}" for i in range(60)], index=agora.minute)
            horario = f"{hora}:{minuto}:00"
            st.markdown("---")
            st.markdown("#### Detalhes do exercício")
            labels = {
                "series": "Séries", "repeticoes": "Repetições (Total)",
                "carga_kg": "Carga (kg)", "descanso_seg": "Descanso entre séries (seg)",
                "isometria_segundos": "Tempo sustentado (seg)",
                "duracao_min": "Duração (min)", "distancia_km": "Distância (km)",
            }
            if optional_workout_load(exercicio_input):
                labels["carga_kg"] = "Peso extra (kg)"
            if exercicio_input == "Subida Escada (Andares)":
                labels["repeticoes"] = "Andares percorridos"
            if exercicio_input in ("Prancha", "L-Sit", "Handstand (Parada de Mãos)"):
                labels["repeticoes"] = "Tentativas / repetições"
            values = {}
            stair_seconds = 0
            columns = st.columns(min(2, len(fields)))
            for index, field in enumerate(fields):
                if field == "carga_kg" and not with_weight:
                    values[field] = 0.0
                    continue
                if field == "descanso_seg":
                    values[field] = rest_seconds
                    continue
                with columns[index % len(columns)]:
                    key = "treino_distancia" if field == "distancia_km" else f"treino_{field}_{exercicio_input}"
                    if field == "duracao_min" and exercicio_input == "Subida Escada (Andares)":
                        values[field] = st.number_input("Duração — minutos", min_value=0, max_value=1440, value=0, step=1, key=key)
                        stair_seconds = st.number_input("Duração — segundos", min_value=0, max_value=59, value=0, step=1,
                                                        key=f"treino_duracao_seg_{exercicio_input}")
                    elif field in ("carga_kg", "distancia_km"):
                        values[field] = st.number_input(labels[field], min_value=0.0, value=0.0,
                                                        step=0.01 if field == "distancia_km" else 0.5, key=key)
                    else:
                        values[field] = st.number_input(labels[field], min_value=0,
                                                        value=1 if field == "series" else 0,
                                                        step=15 if field == "descanso_seg" else 1, key=key)
            isometria_tentativas = values.get("series", values.get("repeticoes", 0)) if "isometria_segundos" in fields else 0
            st.markdown("---")
            humor = st.selectbox("Estado Mental no Treino", ["Normal", "Motivado", "Desmotivado"])
            
            if st.form_submit_button("Salvar treino", use_container_width=True):
                try:
                    values["carga_kg"] = workout_load(exercicio_input, with_weight, values.get("carga_kg", 0))
                except ValueError as error:
                    st.error(str(error))
                    st.stop()
                grupo = next((g for g, l in EXERCICIOS_PRESETADOS.items() if exercicio_input in l), "Outro")
                mochila_json = {"humor": humor, "isometria_tentativas": isometria_tentativas,
                                "isometria_segundos": values.get("isometria_segundos", 0)}
                if exercicio_input == "Subida Escada (Andares)":
                    try:
                        exact_seconds = timing.duration_seconds(values["duracao_min"], stair_seconds)
                    except ValueError as error:
                        st.error(str(error)); st.stop()
                    values["duracao_min"] = timing.duration_minutes(exact_seconds)
                    mochila_json["tempo_treino_segundos"] = exact_seconds
                    mochila_json["origem_tempo_treino"] = "manual"
                elif measured_time and values.get("duracao_min") == measured_time["minutes"]:
                    mochila_json["tempo_treino_segundos"] = measured_time["seconds"]
                    mochila_json["origem_tempo_treino"] = measured_time["source"]
                dados = {
                    "data": str(data_treino), "horario": str(horario), "grupo_muscular": grupo,
                    "exercicio": exercicio_input, "series": int(values.get("series", 0)),
                    "repeticoes": int(values.get("repeticoes", 0)),
                    "carga_kg": float(values.get("carga_kg", 0)),
                    "descanso_seg": int(values.get("descanso_seg", 0)),
                    "duracao_min": int(values.get("duracao_min", 0)),
                    "distancia_km": float(values.get("distancia_km", 0)),
                    "alimentacao_saudavel": "", "alimentacao_besteirol": "",
                    "peso_corporal": 0.0, "dados_extras": mochila_json 
                }
                supabase.table(ACTIVITY_TABLE).insert(dados).execute()
                st.session_state.pop(f"treino_tempo_medido_{exercicio_input}", None)
                st.session_state["solem_feedback"] = "Treino salvo. Seu progresso foi atualizado."
                st.rerun()

    else:
        st.markdown("<h3 style='margin-bottom: 5px; color: #F43F5E;'>🔥 Circuito AMRAP (20 Minutos)</h3>", unsafe_allow_html=True)
        st.markdown("<p style='color: #AAA; margin-bottom: 20px;'>1 Round = 5 Barras Fixas + 10 Flexões + 15 Agachamentos</p>", unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown("##### ⏱️ Cronômetro do Circuito (20:00)")
            html_timer_amrap = """
            <!DOCTYPE html><html><head><style>
                    body { background-color: transparent; color: #E0E0E0; font-family: sans-serif; text-align: center; margin: 0; padding: 0; }
                    .time { font-size: 68px; color: #F43F5E; text-shadow: 0 0 15px rgba(244,63,94,0.5); font-weight: bold; margin: 10px 0 15px 0; transition: color 0.3s; }
                    .time.done { color: #83DCFF; text-shadow: 0 0 20px rgba(131,220,255,0.6); animation: pulseAmrap 1s infinite; }
                    @keyframes pulseAmrap { 0% { opacity: 1; } 50% { opacity: 0.35; } 100% { opacity: 1; } }
                    .btn-group { display: flex; justify-content: center; gap: 10px; flex-wrap: wrap; }
                    .btn { padding: 10px 20px; background-color: #0A0A0A; color: #F43F5E; border: 2px solid #F43F5E; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: bold; transition: all 0.3s; }
                    .btn:hover { background-color: #F43F5E; color: #000; box-shadow: 0 0 10px rgba(244,63,94,0.5); }
                    .status { color: #AAA; font-size: 13px; margin-top: 12px; min-height: 18px; }
            </style></head><body>
                <div class="time" id="display_amrap">20:00</div>
                <div class="btn-group">
                    <button class="btn" onclick="startAmrap()">▶️ Iniciar</button>
                    <button class="btn" onclick="pauseAmrap()">⏸️ Pausar</button>
                    <button class="btn" onclick="resetAmrap()">🔄 Reiniciar</button>
                </div>
                <div class="status" id="status_amrap"></div>
                <script>
                    var TOTAL_AMRAP = 20 * 60; var secsLeftAmrap = TOTAL_AMRAP; var runningAmrap = false; var timerAmrapHandle;
                    var displayAmrap = document.getElementById('display_amrap'); var statusAmrap = document.getElementById('status_amrap');
                    function formatTimeAmrap(s) { var m = Math.floor(s / 60); var rs = s % 60; return (m < 10 ? '0' : '') + m + ':' + (rs < 10 ? '0' : '') + rs; }
                    function beepAmrap() { try { var ctx = new (window.AudioContext || window.webkitAudioContext)(); for (var i = 0; i < 3; i++) { (function(i){ var o = ctx.createOscillator(); var g = ctx.createGain(); o.connect(g); g.connect(ctx.destination); o.type = 'sine'; o.frequency.value = 880; g.gain.setValueAtTime(0.3, ctx.currentTime + i * 0.4); o.start(ctx.currentTime + i * 0.4); o.stop(ctx.currentTime + i * 0.4 + 0.3); })(i); } } catch(e) {} }
                    function startAmrap() { if (runningAmrap || secsLeftAmrap <= 0) return; runningAmrap = true; statusAmrap.innerText = "Cronômetro rodando... bora!";
                        timerAmrapHandle = setInterval(function() { secsLeftAmrap--; if (secsLeftAmrap <= 0) { secsLeftAmrap = 0; displayAmrap.innerText = "FIM!"; displayAmrap.classList.add('done'); statusAmrap.innerText = "⏰ 20 minutos encerrados. Anote seus rounds!"; clearInterval(timerAmrapHandle); runningAmrap = false; beepAmrap(); } else { displayAmrap.innerText = formatTimeAmrap(secsLeftAmrap); } }, 1000); }
                    function pauseAmrap() { runningAmrap = false; clearInterval(timerAmrapHandle); if (secsLeftAmrap > 0) { statusAmrap.innerText = "Pausado."; } }
                    function resetAmrap() { pauseAmrap(); secsLeftAmrap = TOTAL_AMRAP; displayAmrap.classList.remove('done'); displayAmrap.innerText = formatTimeAmrap(secsLeftAmrap); statusAmrap.innerText = ""; }
                </script>
            </body></html>
            """
            components.html(html_timer_amrap, height=230)
        st.write("")
        with st.form("registro_amrap", clear_on_submit=True):
            c_top1, c_top2, c_top3 = st.columns([2, 1, 1])
            with c_top1: data_treino = st.date_input("Data do Treino", value=(datetime.utcnow() - timedelta(hours=3)).date(), key="d_amrap")
            agora = datetime.utcnow() - timedelta(hours=3)
            with c_top2: hora = st.selectbox("Hora", [f"{i:02d}" for i in range(24)], index=agora.hour, key="h_amrap")
            with c_top3: minuto = st.selectbox("Min.", [f"{i:02d}" for i in range(60)], index=agora.minute, key="m_amrap")
            horario = f"{hora}:{minuto}:00"
            st.markdown("---")
            c_round1, c_round2 = st.columns(2)
            with c_round1: rounds = st.number_input("Número TOTAL de Rounds Completos", min_value=0, step=1, value=5)
            with c_round2: humor = st.selectbox("Estado Mental no Treino", ["Normal", "Motivado", "Desmotivado"], key="humor_amrap")
            st.info(f"📊 **Total Projetado:** Serão gravados **{rounds * 5} Barras**, **{rounds * 10} Flexões** e **{rounds * 15} Agachamentos** no histórico.")
            
            if st.form_submit_button("🚀 Gravar AMRAP", use_container_width=True):
                if rounds > 0:
                    mochila_json = {"humor": humor, "isometria_tentativas": 0, "isometria_segundos": 0}
                    dados_barra = { "data": str(data_treino), "horario": str(horario), "grupo_muscular": "Costas", "exercicio": "Barra Fixa (Pronada)", "series": int(rounds), "repeticoes": int(rounds * 5), "carga_kg": 0.0, "descanso_seg": 0, "duracao_min": 20, "distancia_km": 0.0, "alimentacao_saudavel": "", "alimentacao_besteirol": "", "peso_corporal": 0.0, "dados_extras": mochila_json }
                    dados_flexao = dados_barra.copy()
                    dados_flexao.update({"grupo_muscular": "Peitoral", "exercicio": "Flexão", "repeticoes": int(rounds * 10), "duracao_min": 0})
                    dados_agachamento = dados_barra.copy()
                    dados_agachamento.update({"grupo_muscular": "Pernas", "exercicio": "Agachamento", "repeticoes": int(rounds * 15), "duracao_min": 0})
                    supabase.table(ACTIVITY_TABLE).insert([dados_barra, dados_flexao, dados_agachamento]).execute()
                    st.session_state["solem_feedback"] = "Circuito salvo. Os três exercícios estão no seu histórico."
                    st.rerun()
                else: st.error("Insira pelo menos 1 round para registrar o treino.")

# ==========================================
# ABA 2: DASHBOARD FÍSICO
# ==========================================
if pagina == "Evolução física":
    section_intro('SEU HISTÓRICO FÍSICO', 'Veja o quanto você avançou.', 'Compare seus registros de treino e encontre seu próprio ritmo.')
    filtro_tempo_fisico = st.selectbox(
        "Período:",
        PERIODOS_DASHBOARD,
        key="filtro_tempo_dash_fisico"
    )
    df_treinos_dash = filtrar_por_periodo(df_treinos, filtro_tempo_fisico)
    if not df_treinos_dash.empty:
        exercicios_historicos = sorted(set(TODOS_EXERCICIOS) | set(df_treinos_dash['exercicio'].dropna()))
        ex_selecionados = st.multiselect("Filtrar evolução por exercício", options=exercicios_historicos,
                                         default=[], help="Sem seleção, mostra todos os exercícios.")
        df_filtrado = df_treinos_dash[df_treinos_dash['exercicio'].isin(ex_selecionados)].copy() if ex_selecionados else df_treinos_dash.copy()
        df_filtrado['isometria_segundos'] = df_filtrado['dados_extras'].apply(lambda x: safe_get(x, 'isometria_segundos', 0))
        total_dias = df_filtrado['data'].nunique()
        total_reps = int(pd.to_numeric(df_filtrado['repeticoes'], errors='coerce').fillna(0).sum())
        carga_max = pd.to_numeric(df_filtrado['carga_kg'], errors='coerce').max()
        distancia_total = pd.to_numeric(df_filtrado['distancia_km'], errors='coerce').fillna(0).sum()
        duracao_total_seg = sum(timing.record_duration_seconds(row) for row in df_filtrado.to_dict('records'))
        hoje_data = pd.Timestamp(now_local().date())
        reps_treino_hoje = int(pd.to_numeric(df_filtrado.loc[df_filtrado['data'] == hoje_data, 'repeticoes'], errors='coerce').fillna(0).sum())
        if total_reps > 0 or not ex_selecionados:
            goal_panel("Meta diária de repetições", reps_treino_hoje, 200, "repetições")
        st.caption("Os indicadores e gráficos abaixo seguem o período e os exercícios selecionados.")
        
        st.markdown(f"""
        <div class="card-container">
            <div class="neon-card card-cyan"><div class="card-title">Dias treinados</div><div class="card-value">{total_dias}</div></div>
            <div class="neon-card card-emerald"><div class="card-title">Repetições (total)</div><div class="card-value">{total_reps}</div></div>
            <div class="neon-card card-violet"><div class="card-title">Carga máxima</div><div class="card-value">{(carga_max if pd.notna(carga_max) else 0):.1f} kg</div></div>
            <div class="neon-card card-cyan"><div class="card-title">Distância</div><div class="card-value">{distancia_total:.2f} km</div></div>
            <div class="neon-card card-violet"><div class="card-title">Duração</div><div class="card-value">{duracao_total_seg // 60} min {duracao_total_seg % 60:02d} s</div></div>
        </div>
        """, unsafe_allow_html=True)
        st.write("---")
        st.markdown("#### Repetições por dia")
        df_reps = df_filtrado[df_filtrado['repeticoes'] > 0].copy()
        if not df_reps.empty:
            df_reps_dia = df_reps.groupby('data', as_index=False)['repeticoes'].sum().sort_values('data')
            limite_reps = float(df_reps_dia['repeticoes'].max()) * 1.15
            fig_reps = px.bar(df_reps_dia, x='data', y='repeticoes', text_auto=True)
            fig_reps.update_traces(marker_color='#83DCFF', textfont_color='white', textposition='outside',
                                   cliponaxis=False, width=18 * 60 * 60 * 1000)
            fig_reps.update_layout(xaxis_title="", yaxis_title="Total Reps", plot_bgcolor="rgba(0,0,0,0)",
                                   paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"),
                                   margin=dict(l=0, r=0, t=35, b=0), xaxis=dict(showgrid=False, tickformat="%d/%m"),
                                   yaxis=dict(showgrid=False, zeroline=False, range=[0, limite_reps]))
            plotly_card(fig_reps, use_container_width=True)
        else: st.info("Sem dados de repetições para os exercícios selecionados.")
        df_distancia = df_filtrado[df_filtrado['distancia_km'] > 0]
        if not df_distancia.empty:
            st.markdown("#### Distância diária")
            distance_days=df_distancia.groupby('data',as_index=False)['distancia_km'].sum()
            distance_days['Dia']=distance_days['data'].dt.strftime('%d/%m/%Y')
            bar_card(distance_days[['Dia','distancia_km']].rename(columns={'distancia_km':'Distância'}),
                     'Dia','Distância',title='Distância diária',unit='Quilômetros percorridos')

        st.markdown("#### Tempo de cardio e isometria")
        df_dur = df_filtrado[(df_filtrado['isometria_segundos'] > 0) | (df_filtrado['duracao_min'] > 0)].copy()
        if not df_dur.empty:
            df_dur['tempo_total'] = df_dur.apply(lambda row: row['isometria_segundos'] if row['isometria_segundos'] > 0 else timing.record_duration_seconds(row) / 60, axis=1)
            df_dur['tipo_tempo'] = df_dur.apply(lambda row: 'Segundos' if row['isometria_segundos'] > 0 else 'Minutos', axis=1)
            df_dur['dia_formatado'] = df_dur['data'].dt.strftime('%d/%m')
            fig_dur = px.bar(df_dur, x='dia_formatado', y='tempo_total', color='tipo_tempo', text_auto=True, barmode='group')
            fig_dur.update_traces(textfont_color='white')
            fig_dur.update_layout(xaxis_title="", yaxis_title="Tempo (Seg ou Min)", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), xaxis=dict(showgrid=False))
            plotly_card(fig_dur, use_container_width=True)
        else:
            st.info("Sem dados de tempo/isometria para os exercícios selecionados.")
    else: st.warning("Nenhum treino encontrado para o filtro selecionado.")

# ==========================================
# ABA 3: REGISTRO DE ALIMENTAÇÃO
# ==========================================
if pagina == "Alimentação":
    section_intro('CUIDADO DIÁRIO', 'Alimente uma boa rotina.', 'Um espaço para observar sua alimentação, sem julgamentos.')
    with st.form("registro_dieta", clear_on_submit=True):
        st.markdown("<h3 style='margin-bottom: 20px; color: #83DCFF;'>Registrar refeição</h3>", unsafe_allow_html=True)
        data_dieta = st.date_input("Data da Refeição", value=(datetime.utcnow() - timedelta(hours=3)).date(), key="data_dieta")
        c_alim1, c_alim2 = st.columns(2)
        with c_alim1:
            st.markdown("#### Alimentos habituais")
            alim_s_preset = st.multiselect("Selecione os alimentos:", ALIMENTOS_SAUDAVEIS)
            alim_s_extra = st.text_input("Outros (opcional):", placeholder="Ex: Frango, Aveia...")
        with c_alim2:
            st.markdown("#### Outros alimentos")
            alim_b_preset = st.multiselect("Selecione outros alimentos:", ALIMENTOS_BESTEIROL)
            alim_b_extra = st.text_input("Adicionar outros alimentos (opcional):", placeholder="Ex: Cerveja, Doce de leite...")
        if st.form_submit_button("Salvar refeição", use_container_width=True):
            lista_s = alim_s_preset + ([alim_s_extra.strip()] if alim_s_extra.strip() else [])
            lista_b = alim_b_preset + ([alim_b_extra.strip()] if alim_b_extra.strip() else [])
            dados_dieta = { "data": str(data_dieta), "horario": "00:00:00", "grupo_muscular": "Nutrição", "exercicio": "Refeição Diária", "series": 0, "repeticoes": 0, "carga_kg": 0, "descanso_seg": 0, "duracao_min": 0, "distancia_km": 0, "alimentacao_saudavel": ", ".join(lista_s), "alimentacao_besteirol": ", ".join(lista_b), "peso_corporal": 0.0, "dados_extras": {} }
            supabase.table(ACTIVITY_TABLE).insert(dados_dieta).execute()
            st.session_state["solem_feedback"] = "Refeição registrada. Seu diário está atualizado."
            st.rerun()

# ==========================================
# ABA 4: REGISTRO DE PESO
# ==========================================
if pagina == "Peso":
    section_intro('ACOMPANHAMENTO PESSOAL', 'Observe sua trajetória.', 'Registre uma medida para acompanhar as mudanças ao longo do tempo.')
    with st.form("registro_peso", clear_on_submit=True):
        st.markdown("<h3 style='margin-bottom: 20px; color: #BBA6D9;'>Registrar peso</h3>", unsafe_allow_html=True)
        c_p1, c_p2 = st.columns(2)
        with c_p1: data_peso = st.date_input("Data da Pesagem", value=(datetime.utcnow() - timedelta(hours=3)).date(), key="data_peso")
        with c_p2: peso_corporal_input = st.number_input("Seu Peso (kg)", min_value=0.0, step=0.1)
        if st.form_submit_button("Salvar medida", use_container_width=True):
            dados_peso = { "data": str(data_peso), "horario": "00:00:00", "grupo_muscular": "Métricas", "exercicio": "Peso Diário", "series": 0, "repeticoes": 0, "carga_kg": 0, "descanso_seg": 0, "duracao_min": 0, "distancia_km": 0, "alimentacao_saudavel": "", "alimentacao_besteirol": "", "peso_corporal": float(peso_corporal_input), "dados_extras": {} }
            supabase.table(ACTIVITY_TABLE).insert(dados_peso).execute()
            st.session_state["solem_feedback"] = "Medida salva no seu histórico."
            st.rerun()

# ==========================================
# ABA 5: REGISTRO DE ESTUDOS E POMODORO
# ==========================================
if pagina == "Estudar":
    section_intro('MENTE EM MOVIMENTO', 'Um espaço para o foco.', 'Escolha seu próximo tema, concentre-se e registre seu aprendizado.')
    if GENERIC_ACCOUNT:
        st.subheader("Central de foco")
    else:
        st.markdown("<h3 style='margin-bottom: 20px; color: #83DCFF;'>Central de foco · Operação FGV</h3>", unsafe_allow_html=True)

    mensagem_importacao = st.session_state.pop("mensagem_importacao_simulado", None)
    if mensagem_importacao:
        st.success(mensagem_importacao)

    with st.expander("Importar resultado de simulado da IA", expanded=False):
        st.caption(
            "Cole a resposta completa do ChatGPT ou somente o trecho entre "
            "SOLEM_IMPORT_START e SOLEM_IMPORT_END. Nada será gravado antes da confirmação."
        )
        texto_importacao = st.text_area(
            "Resultado estruturado do simulado",
            height=240,
            placeholder="SOLEM_IMPORT_START\n{ ... }\nSOLEM_IMPORT_END",
            key="texto_importacao_simulado"
        )
        hash_texto = hashlib.sha256(texto_importacao.strip().encode("utf-8")).hexdigest() if texto_importacao.strip() else ""

        if st.button("Validar importação", use_container_width=True, key="validar_importacao_simulado"):
            try:
                payload_importacao = extrair_json_importacao_simulado(texto_importacao)
                importacao_preparada = preparar_importacao_simulado(payload_importacao)
                importacao_preparada["hash_texto"] = hash_texto
                st.session_state["importacao_simulado_preparada"] = importacao_preparada
            except ValueError as erro_importacao:
                st.session_state.pop("importacao_simulado_preparada", None)
                st.error(str(erro_importacao))

        importacao_preparada = st.session_state.get("importacao_simulado_preparada")
        if importacao_preparada and importacao_preparada.get("hash_texto") != hash_texto:
            st.info("O conteúdo foi alterado. Clique novamente em Validar importação.")
        elif importacao_preparada:
            if importacao_preparada["erros"]:
                st.error("A importação precisa ser corrigida antes de continuar:")
                for erro in importacao_preparada["erros"]:
                    st.markdown(f"- {erro}")
            else:
                for aviso in importacao_preparada["avisos"]:
                    st.warning(aviso)

                c_imp1, c_imp2, c_imp3, c_imp4, c_imp5 = st.columns(5)
                c_imp1.metric("Questões", importacao_preparada["total_questoes"])
                c_imp2.metric("Corretas", importacao_preparada["total_certas"])
                c_imp3.metric("Erradas", importacao_preparada["total_erradas"])
                c_imp4.metric("Anuladas", importacao_preparada["total_anuladas"])
                c_imp5.metric("Tempo total", formatar_segundos(importacao_preparada["tempo_total_segundos"]))

                st.dataframe(
                    importacao_preparada["preview"],
                    use_container_width=True,
                    hide_index=True
                )

                duplicado = simulado_ja_importado(df_raw, importacao_preparada["importacao_id"])
                if duplicado:
                    st.error(
                        f"O simulado '{importacao_preparada['simulado_id']}' já foi importado. "
                        "Use outro identificador ou remova os registros anteriores na aba Config."
                    )
                else:
                    confirmar_importacao = st.checkbox(
                        "Conferi a prévia e desejo gravar todos os registros",
                        key="confirmar_importacao_simulado"
                    )
                    if st.button(
                        "Importar simulado",
                        use_container_width=True,
                        disabled=not confirmar_importacao,
                        key="executar_importacao_simulado"
                    ):
                        try:
                            supabase.table(ACTIVITY_TABLE).insert(importacao_preparada["registros"]).execute()
                            st.session_state.pop("importacao_simulado_preparada", None)
                            st.session_state["mensagem_importacao_simulado"] = (
                                f"Simulado '{importacao_preparada['simulado_id']}' importado com "
                                f"{importacao_preparada['total_questoes']} questões."
                            )
                            st.rerun()
                        except Exception as erro_banco:
                            st.error(f"Não foi possível gravar o simulado: {erro_banco}")

    prox_disciplina = ROTA_ESTRATEGICA[0]
    if not df_estudos.empty:
        df_ciclo = df_estudos[df_estudos['exercicio'].isin(ROTA_ESTRATEGICA)]
        if not df_ciclo.empty:
            ultima_disciplina = df_ciclo.sort_values(by=['data', 'horario'], ascending=[False, False]).iloc[0]['exercicio']
            idx_atual = ROTA_ESTRATEGICA.index(ultima_disciplina)
            idx_prox = (idx_atual + 1) % len(ROTA_ESTRATEGICA)
            prox_disciplina = ROTA_ESTRATEGICA[idx_prox]
            
    prox_topico_sugerido = obter_pior_topico(df_estudos, prox_disciplina)
    topico_portugues = obter_pior_topico(df_estudos, "Língua Portuguesa")
    topico_matematica = obter_pior_topico(df_estudos, "Matemática e Estatística Aplicada")

    html_bussola = (
        '<div style="background-color: #0A0A0A; border-left: 4px solid #BBA6D9; padding: 18px; border-radius: 8px; margin-bottom: 25px; box-shadow: 0 4px 12px rgba(0,0,0,0.3);">'
        '<span style="color: #83DCFF; font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 1.5px;">🧭 Bússola Inteligente (Foco nos Pontos Fracos)</span><br>'
        '<div style="margin-top: 12px; padding-bottom: 8px; border-bottom: 1px solid #1F1F1F;">'
        '<span style="color: #AAA; font-size: 13px;">ROTAÇÃO PRINCIPAL:</span><br>'
        f'<span style="color: #FFF; font-size: 18px; font-weight: 700;">🎯 {prox_disciplina}</span><br>'
        f'<span style="color: #83DCFF; font-size: 13px; font-weight: 600;">📖 Prioridade: {prox_topico_sugerido}</span>'
        '</div>'
        '<div style="margin-top: 8px; display: flex; gap: 20px;">'
        '<div style="flex: 1;">'
        '<span style="color: #F43F5E; font-size: 12px; font-weight: bold;">⚠️ DIÁRIO: PORTUGUÊS</span><br>'
        f'<span style="color: #DDD; font-size: 13px;">📖 {topico_portugues}</span>'
        '</div>'
        '<div style="flex: 1;">'
        '<span style="color: #F43F5E; font-size: 12px; font-weight: bold;">⚠️ DIÁRIO: MATEMÁTICA</span><br>'
        f'<span style="color: #DDD; font-size: 13px;">📖 {topico_matematica}</span>'
        '</div>'
        '</div>'
        '</div>'
    )
    if GENERIC_ACCOUNT:
        st.info(f"Próximo tema sugerido: {prox_disciplina} · {prox_topico_sugerido}")
    else:
        st.markdown(html_bussola, unsafe_allow_html=True)

    col_pomodoro, col_registro = st.columns([1, 1.5], gap="large")
    with col_pomodoro:
        with st.container(border=True):
            st.markdown("#### ⏱️ Modos de Foco")
            pasta_videos = "edits_motivacionais"
            try: videos_disponiveis = sorted([v for v in os.listdir(pasta_videos) if v.endswith(".mp4")])
            except FileNotFoundError: videos_disponiveis = []

            if "video_recompensa_atual" not in st.session_state or st.session_state.video_recompensa_atual not in videos_disponiveis:
                st.session_state.video_recompensa_atual = random.choice(videos_disponiveis) if videos_disponiveis else None

            video_base64 = ""
            if st.session_state.video_recompensa_atual:
                caminho_video = os.path.join(pasta_videos, st.session_state.video_recompensa_atual)
                with open(caminho_video, 'rb') as v: video_base64 = base64.b64encode(v.read()).decode('utf-8')

            video_tag = ""
            if video_base64: video_tag = "<video class='cinema-video' id='vid-player' controls autoplay><source src='data:video/mp4;base64," + video_base64 + "' type='video/mp4'></video>"
            else: video_tag = "<p style='color:#E0E0E0;'>Nenhum vídeo encontrado, mas o ciclo terminou!</p>"

            c_rw1, c_rw2 = st.columns([2, 1])
            with c_rw1:
                if st.session_state.video_recompensa_atual: st.caption(f"🎬 Recompensa deste ciclo: **{st.session_state.video_recompensa_atual}**")
            with c_rw2:
                if videos_disponiveis and st.button("🔀 Sortear outro", use_container_width=True, key="btn_sortear_video"):
                    st.session_state.video_recompensa_atual = random.choice(videos_disponiveis)
                    st.rerun()

            with st.expander("🎬 Ver um Edit agora (sem rodar o cronômetro)"):
                if videos_disponiveis:
                    video_manual = st.selectbox("Escolha o vídeo:", videos_disponiveis, key="select_video_manual")
                    if st.button("▶️ Assistir Agora", use_container_width=True, key="btn_assistir_manual"): st.video(os.path.join(pasta_videos, video_manual))
                else: st.info("Nenhum vídeo .mp4 encontrado.")

            tipo_timer = st.radio("Selecione o Protocolo:", ["🍅 Pomodoro (Estudo Longo)", "⏱️ Cronômetro (Questões)"], horizontal=False)
            st.write("---")

            if "Pomodoro" in tipo_timer:
                c_pom1, c_pom2 = st.columns(2)
                with c_pom1: minutos_pomodoro = st.number_input("Minutos", min_value=0, value=50, step=1)
                with c_pom2: segundos_pomodoro = st.number_input("Segundos", min_value=0, max_value=59, value=0, step=5)
                total_segundos = int((minutos_pomodoro * 60) + segundos_pomodoro)
                
                if total_segundos > 0:
                    html_pomodoro = """
                    <!DOCTYPE html><html><head><style>
                            body { background-color: transparent; color: #E0E0E0; font-family: sans-serif; text-align: center; margin: 0; padding: 0; }
                            .time { font-size: 65px; color: #83DCFF; text-shadow: 0 0 15px rgba(0,156,166,0.5); font-weight: bold; margin: 10px 0 20px 0; }
                            .btn { padding: 10px 20px; background-color: #0A0A0A; color: #83DCFF; border: 2px solid #83DCFF; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: bold; transition: all 0.3s; }
                            .btn:hover { background-color: #83DCFF; color: #000; box-shadow: 0 0 10px rgba(0,156,166,0.5); }
                    </style></head><body>
                        <div class="time" id="display">[INITIAL_TIME]</div>
                        <button class="btn" onclick="startPomodoro()">▶️ Iniciar Foco</button>
                        <script>
                            let secs = [TOTAL_SECS]; let running = false; const display = document.getElementById('display');
                            function formatTime(s) { const m = Math.floor(s / 60); const rs = s % 60; return (m < 10 ? '0' : '') + m + ':' + (rs < 10 ? '0' : '') + rs; }
                            function startPomodoro() { if(!running && secs > 0) { running = true; let timer = setInterval(() => { secs--; display.innerText = formatTime(secs); if(secs <= 0) { clearInterval(timer); running = false; triggerCinema(); } }, 1000); } }
                            function triggerCinema() {
                                var parentDoc = window.parent.document; var style = parentDoc.createElement('style'); style.id = 'cinema-style';
                                style.innerHTML = `
                                    .cinema-overlay { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background-color: rgba(5, 5, 5, 0.95); z-index: 999999; display: flex; flex-direction: column; justify-content: center; align-items: center; backdrop-filter: blur(10px); }
                                    .cinema-video { width: 80vw; max-height: 75vh; border: 2px solid #83DCFF; border-radius: 12px; box-shadow: 0 0 50px rgba(0, 156, 166, 0.5); outline: none; }
                                    .btn-fechar { margin-top: 25px; padding: 12px 30px; background-color: #0A0A0A; color: #83DCFF; border: 2px solid #83DCFF; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; transition: all 0.3s ease; font-family: sans-serif; }
                                    .btn-fechar:hover { background-color: #83DCFF; color: #000; box-shadow: 0 0 20px rgba(0,156,166,0.6); }
                                `;
                                parentDoc.head.appendChild(style);
                                var overlay = parentDoc.createElement('div'); overlay.className = 'cinema-overlay'; overlay.id = 'cinema-modal';
                                overlay.innerHTML = `
                                    <h2 style="color: #FFF; font-weight: 800; letter-spacing: 2px; margin-bottom: 20px;">⚡ CICLO CONCLUÍDO! RECOMPENSA DESBLOQUEADA ⚡</h2>
                                    [VIDEO_TAG]
                                    <button class="btn-fechar" id="btn-fechar-cinema">FECHAR E VOLTAR AO MODO OPERANTE</button>
                                `;
                                parentDoc.body.appendChild(overlay);
                                var btnFechar = parentDoc.getElementById('btn-fechar-cinema');
                                btnFechar.addEventListener('click', function() { var vid = parentDoc.getElementById('vid-player'); if (vid) { vid.pause(); } overlay.remove(); style.remove(); });
                            }
                        </script>
                    </body></html>
                    """
                    html_pomodoro = html_pomodoro.replace("[TOTAL_SECS]", str(total_segundos)).replace("[INITIAL_TIME]", f"{minutos_pomodoro:02d}:{segundos_pomodoro:02d}").replace("[VIDEO_TAG]", video_tag)
                    components.html(html_pomodoro, height=180)
                else: st.warning("⏱️ Por favor, defina um tempo maior que zero para o ciclo.")
            else:
                html_cronometro = """
                <!DOCTYPE html><html><head><style>
                        body { background-color: transparent; color: #E0E0E0; font-family: sans-serif; text-align: center; margin: 0; padding: 0; }
                        .time { font-size: 65px; color: #83DCFF; text-shadow: 0 0 15px rgba(0,156,166,0.5); font-weight: bold; margin: 10px 0 20px 0; }
                        .btn-group { display: flex; justify-content: center; gap: 10px; flex-wrap: wrap; }
                        .btn { padding: 10px 20px; background-color: #0A0A0A; color: #83DCFF; border: 2px solid #83DCFF; border-radius: 8px; cursor: pointer; font-size: 14px; font-weight: bold; transition: all 0.3s; }
                        .btn:hover { background-color: #83DCFF; color: #000; box-shadow: 0 0 10px rgba(0,156,166,0.5); }
                        .btn-finish { border-color: #BBA6D9; color: #BBA6D9; }
                        .btn-finish:hover { background-color: #BBA6D9; color: #000; box-shadow: 0 0 10px rgba(139,92,246,0.5); }
                </style></head><body>
                    <div class="time" id="display">00:00</div>
                    <div class="btn-group">
                        <button class="btn" onclick="start()">▶️ Iniciar</button>
                        <button class="btn" onclick="pause()">⏸️ Pausar</button>
                        <button class="btn btn-finish" onclick="finish()">✅ Finalizar & Edit</button>
                    </div>
                    <script>
                        let timer; let secs = 0; let running = false; const display = document.getElementById('display');
                        function formatTime(s) { const m = Math.floor(s / 60); const rs = s % 60; return (m < 10 ? '0' : '') + m + ':' + (rs < 10 ? '0' : '') + rs; }
                        function start() { if(!running) { running = true; timer = setInterval(() => { secs++; display.innerText = formatTime(secs); }, 1000); } }
                        function pause() { running = false; clearInterval(timer); }
                        function finish() {
                            if(secs === 0) return; pause();
                            var parentDoc = window.parent.document; var style = parentDoc.createElement('style'); style.id = 'cinema-style';
                            style.innerHTML = `
                                .cinema-overlay { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background-color: rgba(5, 5, 5, 0.95); z-index: 999999; display: flex; flex-direction: column; justify-content: center; align-items: center; backdrop-filter: blur(10px); }
                                .cinema-video { width: 80vw; max-height: 75vh; border: 2px solid #83DCFF; border-radius: 12px; box-shadow: 0 0 50px rgba(0, 156, 166, 0.5); outline: none; }
                                .btn-fechar { margin-top: 25px; padding: 12px 30px; background-color: #0A0A0A; color: #83DCFF; border: 2px solid #83DCFF; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; transition: all 0.3s ease; font-family: sans-serif; }
                                .btn-fechar:hover { background-color: #83DCFF; color: #000; box-shadow: 0 0 20px rgba(0,156,166,0.6); }
                            `;
                            parentDoc.head.appendChild(style);
                            var overlay = parentDoc.createElement('div'); overlay.className = 'cinema-overlay'; overlay.id = 'cinema-modal';
                            overlay.innerHTML = `
                                <h2 style="color: #FFF; font-weight: 800; letter-spacing: 2px; margin-bottom: 20px;">⚡ TEMPO DE RESOLUÇÃO: ${formatTime(secs)} ⚡</h2>
                                [VIDEO_TAG]
                                <button class="btn-fechar" id="btn-fechar-cinema">FECHAR E VOLTAR</button>
                            `;
                            parentDoc.body.appendChild(overlay);
                            var btnFechar = parentDoc.getElementById('btn-fechar-cinema');
                            btnFechar.addEventListener('click', function() { var vid = parentDoc.getElementById('vid-player'); if (vid) { vid.pause(); } overlay.remove(); style.remove(); secs = 0; display.innerText = "00:00"; });
                        }
                    </script>
                </body></html>
                """
                html_cronometro = html_cronometro.replace("[VIDEO_TAG]", video_tag)
                components.html(html_cronometro, height=180)

    with col_registro:
        st.markdown("#### Registrar sessão")
        tipo_sessao = st.radio("Tipo de Sessão", ["🎥 Apenas Vídeo Aula", "📝 Apenas Questões", "🃏 Revisão (Anki)"] + (["📚 Leitura / Prática"] if GENERIC_ACCOUNT else []), horizontal=True)

        if tipo_sessao == "🃏 Revisão (Anki)":
            disciplina = st.selectbox("Deck do Anki", DECKS_ANKI)
            topicos_disponiveis = []
        else:
            index_recomendado = DISCIPLINAS_ESTUDO.index(prox_disciplina) if prox_disciplina in DISCIPLINAS_ESTUDO else 0
            disciplina = st.selectbox("Módulo / Disciplina", DISCIPLINAS_ESTUDO, index=index_recomendado, key="disciplina_estudo_select", accept_new_options=GENERIC_ACCOUNT)
            topicos_disponiveis = ["🎯 Simulado / Visão Geral"] + TOPICOS_EDITAL.get(disciplina, ["Geral"])

        with st.form("registro_estudo", clear_on_submit=True):
            data_estudo = st.date_input("Data da Sessão", value=(datetime.utcnow() - timedelta(hours=3)).date())
            
            if tipo_sessao != "🃏 Revisão (Anki)":
                topicos_selecionados = st.multiselect("Tópicos de estudo" if GENERIC_ACCOUNT else "📖 Tópico(s) do Edital", topicos_disponiveis, accept_new_options=GENERIC_ACCOUNT)
                topicos_str = ", ".join(topicos_selecionados) if topicos_selecionados else "Geral"
            else: topicos_str = "Revisão Espaçada"
            
            tempo_estudo = 0; tempo_video = 0; certas = 0; erradas = 0; cartoes_anki = 0; fonte_questoes = "Não Aplicável"
            st.markdown("---")
            
            if tipo_sessao == "🎥 Apenas Vídeo Aula":
                st.markdown("##### 🎥 Consumo de Conteúdo")
                tempo_video = st.number_input("Tempo de Vídeo Aula (min)", min_value=0, step=15)
                
            elif tipo_sessao == "📝 Apenas Questões":
                st.markdown("##### 📝 Bateria de Questões")
                c_est1, c_est2 = st.columns(2)
                with c_est1:
                    tempo_estudo = st.number_input("Tempo Líquido Resolução (min)", min_value=0, step=15)
                    fonte_questoes = st.selectbox("Fonte das Questões", FONTES_QUESTOES)
                with c_est2:
                    certas = st.number_input("✅ Questões Corretas", min_value=0, step=1)
                    erradas = st.number_input("❌ Questões Erradas", min_value=0, step=1)
                    
            elif tipo_sessao == "🃏 Revisão (Anki)":
                st.markdown("##### 🃏 Sessão de Flashcards")
                c_est1, c_est2 = st.columns(2)
                with c_est1: tempo_estudo = st.number_input("Tempo Líquido (min)", min_value=0, step=10)
                with c_est2: cartoes_anki = st.number_input("🔄 Cartões Revisados", min_value=0, step=10)
                fonte_questoes = "Anki"
            elif tipo_sessao == "📚 Leitura / Prática":
                tempo_estudo = st.number_input("Tempo de leitura ou prática (min)", min_value=0, step=5)

            st.write("")
            if st.form_submit_button("Salvar sessão", use_container_width=True):
                total_q = cartoes_anki if tipo_sessao == "🃏 Revisão (Anki)" else certas + erradas
                mochila_estudo_json = { "topico_edital": topicos_str, "q_certas": certas, "q_erradas": erradas, "tempo_video": tempo_video, "fonte_questoes": fonte_questoes }
                if GENERIC_ACCOUNT:
                    mochila_estudo_json["tipo_sessao"] = "Leitura / Prática" if tipo_sessao == "📚 Leitura / Prática" else tipo_sessao
                horario_br = (datetime.utcnow() - timedelta(hours=3)).strftime("%H:%M:%S")
                dados_estudo = {
                    "data": str(data_estudo), "horario": str(horario_br), "grupo_muscular": "Estudos", "exercicio": disciplina, 
                    "series": 0, "repeticoes": int(total_q), "carga_kg": 0.0, "descanso_seg": 0, "duracao_min": int(tempo_estudo),
                    "distancia_km": 0.0, "alimentacao_saudavel": "", "alimentacao_besteirol": "", "peso_corporal": 0.0, "dados_extras": mochila_estudo_json 
                }
                supabase.table(ACTIVITY_TABLE).insert(dados_estudo).execute()
                st.session_state["solem_feedback"] = "Sessão salva. Mais um passo na sua jornada."
                st.rerun()      

# ==========================================
# ABA 6: BIBLIOTECA DE PROMPTS
# ==========================================
if pagina == "Prompts":
    section_intro('SUA BIBLIOTECA', 'Mais recursos para aprender.', 'Encontre os prompts para praticar, revisar e preparar seus simulados.')
    from solem_workspace_ui import render_prompt_library
    render_prompt_library(carregar_prompts_estudo(), demo=IS_DEMO)

# ==========================================
# ABA 7: DASHBOARD DE ESTUDOS
# ==========================================
if pagina == "Evolução nos estudos":
    section_intro('SEU HISTÓRICO DE ESTUDOS', 'Transforme esforço em clareza.', 'Explore seu desempenho por disciplina e identifique o próximo passo.')
    filtro_tempo_estudos = st.selectbox(
        "Período:",
        PERIODOS_DASHBOARD,
        key="filtro_tempo_dash_estudos"
    )
    df_estudos_dash = filtrar_por_periodo(df_estudos, filtro_tempo_estudos)

    html_motivacional = (
        '<div style="text-align: center; margin-bottom: 25px;">'
        '<p style="color: #83DCFF; font-style: italic; font-size: 16px;">"Se você não gosta do seu destino, não o aceite. Em vez disso, tenha a coragem para transformá-lo naquilo que você quer que ele seja." <br>'
        '<span style="font-weight: bold; color: #FFF;">— Naruto Uzumaki</span></p></div>'
    )
    st.markdown(html_motivacional, unsafe_allow_html=True)
    
    if not GENERIC_ACCOUNT:
        with st.expander("📖 Clique para visualizar o Edital Completo"):
            st.markdown("""
        **MATEMÁTICA E ESTATÍSTICA APLICADA:** I MATEMÁTICA: 1 Cálculo: Funções. Limites. Derivadas. Derivadas Parciais. Máximos e mínimos. Integrais. 2 Álgebra linear: Notação de vetores e matrizes. Produto escalar e produto vetorial. Matriz identidade, inversa e transposta. Transformações lineares. Normas L1 e L2. Autovalores e autovetores. II ESTATÍSTICA: 1 Conceitos de probabilidade. Modelo de probabilidade. Probabilidade condicional. Independência. Variáveis aleatórias. Esperança, variância e covariância. Distribuições contínuas e discretas. Distribuições multidimensionais: matriz de covariância. 2 Estatísticas descritivas. Teorema do Limite Central. Teste de hipótese e intervalo de confiança. Estimador de máxima verossimilhança. Inferência bayesiana. Coeficiente de correlação de Pearson. Diagrama boxplot e avaliação de outliers.
        
        **CIÊNCIA DE DADOS:** 1 Aprendizado supervisionado: Regressão e Classificação. Métricas de avaliação. Overfitting e underfitting de modelos. Regularização. Seleção de modelos. Validação cruzada. Conjunto de treino, validação e teste. Trade off entre variância e viés. Regressão Linear e Regressão Logística. Árvores de Decisão e random forests. SVM. K-NN. 2 Aprendizado não-supervisionado: Redução de dimensionalidade: PCA. K-Means. Mistura de Gaussianas. Regras de Associação. 3 Redes neurais artificiais: Definições e arquitetura. Funções de ativação. Otimização: método do gradiente, método do gradiente estocástico e backpropagation. Métodos de regularização: penalização com normas L1 e L2. CNN. 4 Machine Learning aplicado. Noções de visão computacional com CNN. Classificação de imagens e detecção de objetos. Noções de processamento de linguagem natural. 5 ETL. 6 Manipulação, tratamento e visualização de dados. 7 Inteligência artificial. 7.1 Análise de dados (Pandas, NumPy, Jupiter, R). 7.2 Aprendizado de máquina. 7.2.1 Técnicas de classificação. 7.2.2 Técnicas de regressão. 7.2.3 Técnicas de agrupamento. 7.2.4 Técnicas de redução de dimensionalidade. 7.2.5 Técnicas de associação. 7.2.6 Sistemas de recomendação. 8 Processamento de linguagem natural (PLN). 9 Visão computacional. 10 Deep learning. 11 Mineração de Dados. 12 Ferramenta SAS.
        
        **LINGUAGENS DE PROGRAMAÇÃO E SOFTWARES EM CIÊNCIAS DE DADOS:** 1 Python e suas bibliotecas: Numpy, Matplotlib, Seaborn, Streamlit, Pandas, Scipy, TensorFlow, Keras e Pytorch. 2 R e suas bibliotecas. 3 Apache Hadoop e Apache Spark.
        
        **BANCO DE DADOS:** 1 Modelagem de dados (conceitual, lógica e física). 2 Abordagem relacional. 3 Normalização das estruturas de dados. 4 Integridade referencial. 5 Metadados. 6 Modelagem dimensional. 7 Linguagem de consulta estruturada (SQL). 8 Linguagem de definição de dados (DDL). 9 Linguagem de manipulação de dados (DML). 10 SGBD. 11 Propriedades de banco de dados. 12 Banco de dados NoSQL. 13 Banco de dados em memória. 14 Data lakes e soluções para big data. 
        
        **MODULO I - CONHECIMENTOS GERAIS (PARA TODOS OS CARGOS/PERFIS)**
        
        **LÍNGUA PORTUGUESA:** 1 Compreensão e interpretação de textos de gêneros variados. 2 Reconhecimento de tipos e gêneros textuais. 3 Domínio da ortografia oficial. 4 Domínio dos mecanismos de coesão textual. 4.1 Emprego de elementos de referenciação, substituição e repetição, de conectores e de outros elementos de sequenciação textual. 4.2 Emprego de tempos e modos verbais. 5 Domínio da estrutura morfossintática do período. 5.1 Emprego das classes de palavras. 5.2 Relações de coordenação entre orações e entre termos da oração. 5.3 Relações de subordinação entre orações e entre termos da oração. 5.4 Emprego dos sinais de pontuação. 5.5 Concordância verbal e nominal. 5.6 Regência verbal e nominal. 5.7 Emprego do sinal indicativo de crase. 5.8 Colocação dos pronomes átonos. 6 Reescrita de frases e parágrafos do texto. 6.1 Significação das palavras. 6.2 Substituição de palavras ou de trechos de texto. 6.3 Reorganização da estrutura de orações e de períodos do texto. 6.4 Reescrita de textos de diferentes gêneros e níveis de formalidade.
        
        **LÍNGUA INGLESA:** 1 Compreensão de textos em língua inglesa e itens gramaticais relevantes para o entendimento dos sentidos dos textos.
        
        **RACIOCÍNIO LÓGICO:** 1 Estruturas lógicas. 2 Lógica de argumentação: analogias, inferências, deduções e conclusões. 3 Lógica sentencial (ou proposicional). 3.1 Proposições simples e compostas. 3.2 Tabelas-verdade. 3.3 Equivalências. 3.4 Diagramas lógicos. 4 Lógica de primeira ordem. 5 Raciocínio lógico envolvendo problemas aritméticos, geométricos e matriciais
        
        **ATUALIDADES E INTELIGÊNCIA ARTIFICIAL:** 1 Tópicos relevantes e atuais de diversas áreas, tais como segurança, transportes, política, economia, sociedade, educação, saúde, cultura, tecnologia, energia, relações internacionais, desenvolvimento sustentável e ecologia. 2 Inteligência Artificial: fundamentos e aplicações: conceitos de inteligência artificial; aprendizado da máquina; introdução aos modelos generativos e modelos de linguagem; ética, governança e privacidade em IA.
        
        **LEGISLAÇÃO ACERCA DE SEGURANÇA DA INFORMAÇÃO E PROTEÇÃO DE DADOS:** 1 Lei nº 12.527/2011 (Lei de Acesso à Informação): capítulos I, II, III, IV e V; Dec. nº 7.724 e nº 7845. 2 Lei nº 12.737/2012 (Lei de Delitos Informáticos): art. 2º. 3 Lei nº 12.965/2014 (Marco Civil da Internet): capítulos II, Seção I, e III, Seções I e II. 4 Lei nº 13.709/2018 (Lei Geral de Proteção de Dados Pessoais – LGPD): capítulos I, II, III, IV, VII, VIII
            """)

    meta_diaria = DEFAULTS["checkup_targets"]["questions"] if GENERIC_ACCOUNT else 150
    questoes_hoje = 0
    if not df_estudos_dash.empty:
        df_estudos_dash['data_real'] = pd.to_datetime(df_estudos_dash['data'])
        df_estudos_dash['fonte_questoes'] = df_estudos_dash['dados_extras'].apply(lambda x: safe_get(x, 'fonte_questoes', 'Não Informada'))
        hoje_data = (pd.Timestamp.utcnow() - pd.Timedelta(hours=3)).normalize().tz_localize(None)
        df_hoje_est = df_estudos_dash[(df_estudos_dash['data_real'] == hoje_data) & (df_estudos_dash['fonte_questoes'] != 'Anki')]
        if not df_hoje_est.empty: questoes_hoje = int(df_hoje_est['repeticoes'].sum())
            
    goal_panel("Meta diária de questões", questoes_hoje, meta_diaria, "questões")

    st.markdown("### Seu desempenho")
    if not df_estudos_dash.empty:
        df_estudos_dash['q_certas'] = df_estudos_dash['dados_extras'].apply(lambda x: safe_get(x, 'q_certas', 0))
        df_estudos_dash['q_erradas'] = df_estudos_dash['dados_extras'].apply(lambda x: safe_get(x, 'q_erradas', 0))
        df_estudos_dash['topico_edital'] = df_estudos_dash['dados_extras'].apply(lambda x: safe_get(x, 'topico_edital', safe_get(x, 'topico', 'Geral')))
        df_estudos_dash['tempo_video'] = df_estudos_dash['dados_extras'].apply(lambda x: safe_get(x, 'tempo_video', 0))
        df_estudos_dash['tempo_analise_min'] = df_estudos_dash.apply(
            lambda row: (
                float(safe_get(row['dados_extras'], 'tempo_segundos_exato')) / 60
                if safe_get(row['dados_extras'], 'tempo_segundos_exato') is not None
                else float(row['duracao_min'])
            ),
            axis=1
        )
        
        fontes_unicas = df_estudos_dash['fonte_questoes'].unique().tolist()
        fonte_filtro = st.selectbox("Filtrar Dashboard pela Fonte das Questões:", ["Todas as Fontes"] + fontes_unicas)
        df_dash_est = df_estudos_dash.copy()
        if fonte_filtro != "Todas as Fontes": df_dash_est = df_dash_est[df_dash_est['fonte_questoes'] == fonte_filtro]
            
        df_questoes_reais = df_dash_est[df_dash_est['fonte_questoes'] != 'Anki']
        df_anki = df_dash_est[df_dash_est['fonte_questoes'] == 'Anki']
        
        total_certas = df_questoes_reais['q_certas'].sum()
        total_erradas = df_questoes_reais['q_erradas'].sum()
        total_questoes = int(df_questoes_reais['repeticoes'].sum()) 
        taxa_acerto = (total_certas / (total_certas + total_erradas) * 100) if (total_certas + total_erradas) > 0 else 0
        
        tempo_total_min = float(df_dash_est['tempo_analise_min'].sum())
        tempo_anki_total_min = float(df_anki['tempo_analise_min'].sum())
        
        st.markdown(f"""
        <div class="card-container">
            <div class="neon-card card-cyan"><div class="card-title">Horas líquidas</div><div class="card-value">{(tempo_total_min / 60):.1f}h</div></div>
            <div class="neon-card card-violet"><div class="card-title">Taxa de acerto global</div><div class="card-value">{taxa_acerto:.1f}%</div></div>
            <div class="neon-card card-emerald"><div class="card-title">Questões</div><div class="card-value">{total_questoes}</div></div>
            <div class="neon-card card-orange"><div class="card-title">Horas revisão anki</div><div class="card-value">{(tempo_anki_total_min / 60):.1f}h</div></div>
        </div>
        """, unsafe_allow_html=True)
        
        st.write("---")
        st.markdown("#### Tópicos que merecem atenção")
        st.markdown("<span style='color: #AAA; font-size: 14px;'>Mostrando os tópicos que você mais errou (mínimo de 5 questões resolvidas).</span>", unsafe_allow_html=True)
        
        df_criticos = df_questoes_reais.copy()
        df_criticos_agg = df_criticos.groupby(['exercicio', 'topico_edital'], as_index=False)[['q_certas', 'q_erradas']].sum()
        df_criticos_agg['total_q'] = df_criticos_agg['q_certas'] + df_criticos_agg['q_erradas']
        df_criticos_agg = df_criticos_agg[df_criticos_agg['total_q'] >= 5]
        
        if not df_criticos_agg.empty:
            df_criticos_agg['% Acerto'] = (df_criticos_agg['q_certas'] / df_criticos_agg['total_q']) * 100
            df_criticos_agg = df_criticos_agg.sort_values('% Acerto', ascending=True).head(5) 
            df_criticos_agg['topico_curto'] = df_criticos_agg['topico_edital'].apply(lambda x: str(x)[:50] + '...' if len(str(x)) > 50 else str(x))
            df_criticos_agg['Label'] = df_criticos_agg['exercicio'] + " - " + df_criticos_agg['topico_curto']
            
            fig_crit = px.bar(df_criticos_agg, x='% Acerto', y='Label', orientation='h', color='% Acerto', color_continuous_scale="Reds_r", text_auto='.1f')
            fig_crit.update_traces(texttemplate='%{x:.1f}%', textposition='outside', textfont_color='white')
            fig_crit.update_layout(xaxis_title="Taxa de Acerto (%)", yaxis_title="", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), coloraxis_showscale=False, xaxis=dict(showgrid=False, range=[0, 110]), yaxis=dict(showgrid=False, autorange="reversed"))
            plotly_card(fig_crit, use_container_width=True)
        else: st.success("✔️ Não há dados críticos suficientes (resolva mais questões para a IA mapear suas fraquezas).")

        st.write("---")
        st.markdown("#### Tópicos menos explorados")
        st.markdown("<span style='color: #AAA; font-size: 14px;'>Mostrando os subtópicos que você praticamente não tocou ainda.</span>", unsafe_allow_html=True)
        
        df_poucas_q = df_questoes_reais.copy()
        df_poucas_q_agg = df_poucas_q.groupby(['exercicio', 'topico_edital'], as_index=False).agg(total_questoes=('repeticoes', 'sum'))
        df_poucas_q_agg = df_poucas_q_agg.sort_values('total_questoes', ascending=True).head(10)

        if not df_poucas_q_agg.empty:
            df_poucas_q_agg['topico_curto'] = df_poucas_q_agg['topico_edital'].apply(lambda x: str(x)[:45] + '...' if len(str(x)) > 45 else str(x))
            df_poucas_q_agg['Label'] = df_poucas_q_agg['exercicio'] + " - " + df_poucas_q_agg['topico_curto']

            fig_menos = px.bar(df_poucas_q_agg, x='total_questoes', y='Label', orientation='h', color='total_questoes', color_continuous_scale="Blues", text_auto=True)
            limite_visual_menos = max(float(df_poucas_q_agg['total_questoes'].max()) * 2.5, 1)
            fig_menos.update_traces(textposition='outside', textfont_color='white')
            fig_menos.update_layout(xaxis_title="Total de Questões Resolvidas", yaxis_title="", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), coloraxis_showscale=False, xaxis=dict(showgrid=False, range=[0, limite_visual_menos]), yaxis=dict(showgrid=False, autorange="reversed"))
            plotly_card(fig_menos, use_container_width=True)
        else:
            st.info("✔️ Não há dados suficientes para gerar este gráfico.")

        st.write("---")
        with st.container():
            st.markdown("#### Questões por dia")
            df_q_dia = df_questoes_reais.groupby('data', as_index=False)['repeticoes'].sum().sort_values('data')
            df_q_dia['data_format'] = pd.to_datetime(df_q_dia['data'])

            df_q_dia_exibido = df_q_dia.copy()
            intervalo_exibido = None
            if not df_q_dia.empty:
                primeira_data = df_q_dia['data_format'].min().date()
                ultima_data = df_q_dia['data_format'].max().date()
                data_inicial_padrao = max(primeira_data, ultima_data - timedelta(days=9))

                if primeira_data < ultima_data:
                    periodo_selecionado = st.slider(
                        "Arraste para selecionar o período",
                        min_value=primeira_data,
                        max_value=ultima_data,
                        value=(data_inicial_padrao, ultima_data),
                        format="DD/MM/YYYY",
                        key="periodo_grafico_questoes"
                    )
                else:
                    periodo_selecionado = (primeira_data, ultima_data)

                inicio_selecionado = pd.Timestamp(periodo_selecionado[0])
                fim_selecionado = pd.Timestamp(periodo_selecionado[1])
                df_q_dia_exibido = df_q_dia[
                    df_q_dia['data_format'].between(inicio_selecionado, fim_selecionado)
                ]
                intervalo_exibido = [
                    inicio_selecionado - pd.Timedelta(hours=12),
                    fim_selecionado + pd.Timedelta(hours=12)
                ]

            fig_q_dia = px.bar(df_q_dia_exibido, x='data_format', y='repeticoes', text_auto=True)
            fig_q_dia.update_traces(
                marker_color='#BBA6D9',
                textfont_color='white',
                width=18 * 60 * 60 * 1000,
                hovertemplate="Data: %{x|%d/%m/%Y}<br>Questões: %{y}<extra></extra>"
            )

            fig_q_dia.update_layout(
                xaxis_title="",
                yaxis_title="Total de Questões",
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#E0E0E0"),
                height=560,
                bargap=0.12,
                xaxis=dict(
                    showgrid=False,
                    tickangle=0,
                    tickformat="%d/%m",
                    dtick=24 * 60 * 60 * 1000,
                    range=intervalo_exibido
                ),
                yaxis=dict(showgrid=False, showticklabels=False, ticks="", zeroline=False),
                margin=dict(l=0, r=0, t=30, b=25)
            )
            plotly_card(fig_q_dia, use_container_width=True)

        st.write("---")
        st.markdown("#### 🗓️ Cronograma Estratégico (Próximos 30 Dias)")
        hoje_cron = (datetime.utcnow() - timedelta(hours=3)).replace(hour=0, minute=0, second=0, microsecond=0)
        dias_cron = [hoje_cron + timedelta(days=i) for i in range(30)]
        dias_semana_map = {0:"Seg", 1:"Ter", 2:"Qua", 3:"Qui", 4:"Sex", 5:"Sáb", 6:"Dom"}
        indices_topicos = {disc: 0 for disc in ROTA_ESTRATEGICA}
        cronograma_dados = []
        for i, dia in enumerate(dias_cron):
            disc_atual = ROTA_ESTRATEGICA[i % len(ROTA_ESTRATEGICA)]
            lista_topicos = [t for t in TOPICOS_EDITAL.get(disc_atual, ["Geral"]) if "Simulado" not in t]
            if not lista_topicos: lista_topicos = ["Revisão / Exercícios Gerais"]
            topico_atual = lista_topicos[indices_topicos[disc_atual] % len(lista_topicos)]
            indices_topicos[disc_atual] += 1
            cronograma_dados.append({ "Data": dia.strftime("%d/%m"), "Dia da Semana": dias_semana_map[dia.weekday()], "Disciplina de Rodízio": disc_atual, "Assunto (Subdisciplina)": topico_atual })
        df_cronograma = pd.DataFrame(cronograma_dados)
        st.dataframe(df_cronograma, use_container_width=True, hide_index=True, height=250)
        st.write("Sugestões de revisão; adapte seu planejamento na aba Cronograma." if GENERIC_ACCOUNT else "*Lembre-se: Matemática e Português devem ser incluídos diariamente, independente da Disciplina de Rodízio do dia.*")

        st.write("---")
        with st.container(border=True):
            st.markdown("#### Acerto por disciplina")
            df_acertos = df_questoes_reais.groupby('exercicio', as_index=False)[['q_certas', 'q_erradas']].sum()
            df_acertos['total'] = df_acertos['q_certas'] + df_acertos['q_erradas']
            df_acertos = df_acertos[df_acertos['total'] > 0]
            if not df_acertos.empty:
                df_acertos['% Acerto'] = (df_acertos['q_certas'] / df_acertos['total']) * 100
                fig_a = px.bar(df_acertos, x='exercicio', y='% Acerto', color='% Acerto', color_continuous_scale="Teal")
                fig_a.update_traces(texttemplate='%{y:.1f}%', textposition='outside', textfont_color='white', cliponaxis=False)
                fig_a.update_layout(xaxis_title="", yaxis_title="", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), coloraxis_showscale=False, yaxis=dict(showgrid=False, range=[0, 110]), xaxis=dict(showgrid=False))
                plotly_card(fig_a, card=False)
            else: st.info("Registre 'Questões Corretas/Erradas' para gerar este gráfico.")

        st.markdown("---")
        st.markdown("#### Análise por tópico de estudo" if GENERIC_ACCOUNT else "#### Análise por tópico do edital")
        disciplinas_unicas = df_dash_est['exercicio'].unique().tolist()
        disciplina_selecionada = st.selectbox("Filtrar Tópicos por Disciplina:", ["Visão Geral (Todas)"] + disciplinas_unicas)
        df_tops = df_dash_est.copy()
        if disciplina_selecionada != "Visão Geral (Todas)": df_tops = df_tops[df_tops['exercicio'] == disciplina_selecionada]
            
        if not df_tops.empty:
            df_topicos_agg = df_tops.groupby(['exercicio', 'topico_edital'], as_index=False).agg(duracao_min=('tempo_analise_min', 'sum'), certas=('q_certas', 'sum'), erradas=('q_erradas', 'sum'))
            df_topicos_agg['horas'] = df_topicos_agg['duracao_min'] / 60
            df_topicos_agg['total_q'] = df_topicos_agg['certas'] + df_topicos_agg['erradas']
            df_topicos_agg['% Acerto'] = (df_topicos_agg['certas'] / df_topicos_agg['total_q']) * 100
            df_topicos_agg['% Acerto'] = df_topicos_agg['% Acerto'].fillna(0)
            df_topicos_agg['topico_curto'] = df_topicos_agg['topico_edital'].apply(lambda x: str(x)[:45] + '...' if len(str(x)) > 45 else str(x))
            
            c_top1, c_top2 = st.columns(2)
            with c_top1:
                with st.container(border=True):
                    st.markdown("##### Tempo investido (horas)")
                    df_top_horas = df_topicos_agg.sort_values('horas', ascending=True).tail(10)
                    if df_top_horas['horas'].sum() > 0:
                        fig_t = px.bar(df_top_horas, y='topico_curto', x='horas', orientation='h', color='horas', color_continuous_scale="Teal", hover_data={'topico_edital': True, 'exercicio': True})
                        fig_t.update_traces(texttemplate='%{x:.1f}h', textposition='auto')
                        fig_t.update_layout(xaxis_title="", yaxis_title="", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), coloraxis_showscale=False, xaxis=dict(showgrid=False), yaxis=dict(showgrid=False))
                        plotly_card(fig_t, card=False)
                    else: st.info("Sem registro de horas para os tópicos filtrados.")
                    
            with c_top2:
                with st.container(border=True):
                    st.markdown("##### Taxa de acerto (%)")
                    df_top_acertos = df_topicos_agg[df_topicos_agg['total_q'] > 0].sort_values('% Acerto', ascending=True).tail(10)
                    if not df_top_acertos.empty:
                        fig_q = px.bar(df_top_acertos, y='topico_curto', x='% Acerto', orientation='h', color='% Acerto', color_continuous_scale="Teal", hover_data={'topico_edital': True, 'total_q': True, 'exercicio': True})
                        fig_q.update_traces(texttemplate='%{x:.1f}%', textposition='outside', textfont_color='white', cliponaxis=False)
                        fig_q.update_layout(xaxis_title="", yaxis_title="", plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#E0E0E0"), coloraxis_showscale=False, xaxis=dict(showgrid=False, range=[0, 110]), yaxis=dict(showgrid=False))
                        plotly_card(fig_q, card=False)
                    else: st.info("Cadastre Acertos/Erros para mapear seu desempenho por tópico.")
        else: st.info("Nenhuma sessão acadêmica cadastrada para essa disciplina.")
    else: st.info("Não há dados de estudo no período selecionado.")

# ==========================================
# ABA 8: GERENCIAR
# ==========================================
if pagina in ("Configurações", "Treino", "Estudar"):
    if pagina == "Configurações":
        section_intro('SEUS REGISTROS', 'Organize seu histórico.', 'Consulte e ajuste as informações que fazem parte da sua jornada.')
    else:
        st.markdown("### Editar ou excluir registros")
    df_manage = df_raw.copy()
    if not df_manage.empty:
        df_manage = df_manage[~df_manage["dados_extras"].apply(lambda x: safe_get(x, "language_schema") == 1)]
    if pagina in ("Estudar", "Configurações"):
        st.caption("Sessões de idioma podem ser editadas em Idiomas → Histórico e edição.")
    if pagina == "Treino" and not df_manage.empty:
        df_manage = df_manage[~df_manage['grupo_muscular'].isin(['Estudos', 'Nutrição', 'Métricas'])]
    elif pagina == "Estudar" and not df_manage.empty:
        df_manage = df_manage[df_manage['grupo_muscular'] == 'Estudos']
    if not df_manage.empty:
        st.markdown("### Seus registros individuais" if pagina != "Configurações" else "### Gerenciar registros")
        df_manage['data_formatada'] = pd.to_datetime(df_manage['data']).dt.strftime('%d/%m/%Y')
        
        def formatar_registro(row):
            if row['grupo_muscular'] == 'Nutrição': return "🍏 DIETA"
            elif row['grupo_muscular'] == 'Métricas': return f"⚖️ PESO ({row['peso_corporal']}kg)"
            elif row['grupo_muscular'] == 'Estudos': return f"📚 ESTUDO: {row['exercicio']} ({row['duracao_min']} min)"
            else: return f"🏋️ {row['exercicio']} ({row['repeticoes']} reps)"

        if pagina == "Configurações":
            opcoes_registros = df_manage.apply(lambda row: f"ID: {row['id']} | {row['data_formatada']} - {formatar_registro(row)}", axis=1).tolist()
            registro_selecionado = st.selectbox("Selecione o Registro para Editar/Excluir:", opcoes_registros)
            id_real = int(registro_selecionado.split("ID: ")[1].split(" |")[0])
        else:
            ordered = df_manage.sort_values(["data", "horario", "id"], ascending=False)
            page_count = (len(ordered) + 19) // 20
            page_number = st.selectbox("Página do histórico", list(range(1, page_count + 1)), key=f"manage_page_{pagina}") if page_count > 1 else 1
            st.caption("O total do Check-up soma o dia; cada cartão abaixo é uma sessão independente.")
            for _, record in ordered.iloc[(page_number - 1) * 20:page_number * 20].iterrows():
                record_id = int(record["id"])
                with st.container(border=True):
                    info, edit_action, delete_action = st.columns([5, 1, 1], vertical_alignment="center")
                    with info:
                        st.markdown(f"**{formatar_registro(record)}**")
                        st.caption(f"{record['data_formatada']} às {str(record['horario'])[:5]} · Registro #{record_id}")
                        if record['exercicio'] == "Subida Escada (Andares)":
                            total_seconds = timing.record_duration_seconds(record)
                            st.caption(f"Duração: {total_seconds // 60} min {total_seconds % 60:02d} s")
                    with edit_action:
                        if st.button("Editar", key=f"manage_edit_{pagina}_{record_id}"):
                            st.session_state[f"manage_selected_{pagina}"] = record_id
                            st.session_state.pop(f"manage_delete_{pagina}", None)
                            st.rerun()
                    with delete_action:
                        if st.button("Excluir", key=f"manage_delete_button_{pagina}_{record_id}"):
                            st.session_state[f"manage_delete_{pagina}"] = record_id
                            st.rerun()
            pending_id = st.session_state.get(f"manage_delete_{pagina}")
            pending = df_manage[df_manage["id"] == pending_id]
            if not pending.empty:
                record = pending.iloc[0]
                st.warning(f"Excluir somente o registro #{pending_id}: {record['exercicio']} em {record['data_formatada']} às {str(record['horario'])[:5]}? Esta ação é permanente.")
                confirm, cancel = st.columns(2)
                with confirm:
                    if st.button("Confirmar exclusão deste registro", key=f"manage_confirm_{pagina}_{pending_id}", type="primary"):
                        supabase.table(ACTIVITY_TABLE).delete().eq("id", int(pending_id)).execute()
                        st.session_state.pop(f"manage_delete_{pagina}", None)
                        if st.session_state.get(f"manage_selected_{pagina}") == pending_id:
                            st.session_state.pop(f"manage_selected_{pagina}", None)
                        st.session_state["solem_feedback"] = "Sessão excluída; as outras sessões do dia foram preservadas."
                        st.rerun()
                with cancel:
                    if st.button("Cancelar", key=f"manage_cancel_{pagina}_{pending_id}"):
                        st.session_state.pop(f"manage_delete_{pagina}", None)
                        st.rerun()
                st.stop()
            id_real = st.session_state.get(f"manage_selected_{pagina}")
            if id_real not in df_manage["id"].tolist():
                st.caption("Toque em Editar em uma sessão para abrir apenas aquele registro.")
                st.stop()
        st.write("---")
        
        def dismiss_record_editor(page=pagina):
            st.session_state.pop(f"manage_selected_{page}", None)

        def render_record_editor():
            row_data = df_manage[df_manage['id'] == id_real].iloc[0]
            is_estudo = row_data['grupo_muscular'] == 'Estudos'
            is_nutricao = row_data['grupo_muscular'] == 'Nutrição'
            is_peso = row_data['grupo_muscular'] == 'Métricas'
            is_treino = not (is_estudo or is_nutricao or is_peso)

            extras = row_data['dados_extras']
            if isinstance(extras, str):
                try: extras = json.loads(extras)
                except: extras = {}
            elif not isinstance(extras, dict): extras = {}

            if is_estudo:
                is_anki_default = extras.get('fonte_questoes') == 'Anki' or row_data['exercicio'] in DECKS_ANKI
                has_video = int(extras.get('tempo_video', 0)) > 0
                has_questoes = int(extras.get('q_certas', 0)) > 0 or int(extras.get('q_erradas', 0)) > 0

                if is_anki_default: tipo_padrao = "🃏 Revisão (Anki)"
                elif has_video and not has_questoes: tipo_padrao = "🎥 Apenas Vídeo Aula"
                else: tipo_padrao = "📝 Apenas Questões"
                if GENERIC_ACCOUNT and extras.get("tipo_sessao") == "Leitura / Prática":
                    tipo_padrao = "📚 Leitura / Prática"
                tipos_edit = ["🎥 Apenas Vídeo Aula", "📝 Apenas Questões", "🃏 Revisão (Anki)"] + (["📚 Leitura / Prática"] if GENERIC_ACCOUNT else [])

                st.write("---")
                tipo_sessao_edit = st.radio(
                    "Mudar Tipo de Sessão (Corrija se registrou errado):",
                    tipos_edit,
                    index=tipos_edit.index(tipo_padrao),
                    horizontal=True, key=f"radio_tipo_edit_{id_real}"
                )

            with st.form(f"form_edit_{id_real}"):
                st.markdown(f"#### ✏️ Editar Dados do Registro (ID: {id_real})")
                c1, c2 = st.columns(2)
                with c1: new_date = st.date_input("Data", value=pd.to_datetime(row_data['data']).date())
                with c2:
                    try: time_obj = pd.to_datetime(row_data['horario']).time()
                    except: time_obj = (datetime.utcnow() - timedelta(hours=3)).time()
                    new_time = st.time_input("Horário", value=time_obj)
                st.write("")

                if is_estudo:
                    if tipo_sessao_edit == "🃏 Revisão (Anki)":
                        idx_ex = DECKS_ANKI.index(row_data['exercicio']) if row_data['exercicio'] in DECKS_ANKI else 0
                        new_ex = st.selectbox("Deck do Anki", DECKS_ANKI, index=idx_ex)
                        c3, c4 = st.columns(2)
                        with c3:
                            dur_val = row_data.get('duracao_min', 0)
                            new_dur = st.number_input("Tempo Líquido (min)", min_value=0, value=int(dur_val if pd.notnull(dur_val) else 0))
                        with c4:
                            rep_val = row_data.get('repeticoes', 0)
                            new_cartoes = st.number_input("Cartões Revisados", min_value=0, value=int(rep_val if pd.notnull(rep_val) else 0))
                        new_topicos = []; new_certas = 0; new_erradas = 0; new_vid = 0; new_fonte = "Anki"

                    elif tipo_sessao_edit == "🎥 Apenas Vídeo Aula":
                        idx_ex = DISCIPLINAS_ESTUDO.index(row_data['exercicio']) if row_data['exercicio'] in DISCIPLINAS_ESTUDO else 0
                        new_ex = st.selectbox("Disciplina", DISCIPLINAS_ESTUDO, index=idx_ex)
                        topicos_disp = ["🎯 Simulado / Visão Geral"] + TOPICOS_EDITAL.get(new_ex, ["Geral"])
                        old_topicos_str = extras.get('topico_edital', 'Geral')
                        old_topicos_list = [t.strip() for t in old_topicos_str.split(',')] if old_topicos_str else []
                        valid_old_topicos = [t for t in old_topicos_list if t in topicos_disp]
                        new_topicos = st.multiselect("Tópicos de estudo" if GENERIC_ACCOUNT else "Tópico(s) do Edital", topicos_disp, default=valid_old_topicos)
                        new_vid = st.number_input("Tempo Vídeo (min)", min_value=0, value=int(extras.get('tempo_video', 0)))
                        new_dur = 0; new_certas = 0; new_erradas = 0; new_cartoes = 0; new_fonte = "Não Aplicável"

                    elif tipo_sessao_edit == "📝 Apenas Questões":
                        idx_ex = DISCIPLINAS_ESTUDO.index(row_data['exercicio']) if row_data['exercicio'] in DISCIPLINAS_ESTUDO else 0
                        new_ex = st.selectbox("Disciplina", DISCIPLINAS_ESTUDO, index=idx_ex)
                        topicos_disp = ["🎯 Simulado / Visão Geral"] + TOPICOS_EDITAL.get(new_ex, ["Geral"])
                        old_topicos_str = extras.get('topico_edital', 'Geral')
                        old_topicos_list = [t.strip() for t in old_topicos_str.split(',')] if old_topicos_str else []
                        valid_old_topicos = [t for t in old_topicos_list if t in topicos_disp]
                        new_topicos = st.multiselect("Tópicos de estudo" if GENERIC_ACCOUNT else "Tópico(s) do Edital", topicos_disp, default=valid_old_topicos)
                        c3, c4, c5 = st.columns(3)
                        with c3:
                            dur_val = row_data.get('duracao_min', 0)
                            new_dur = st.number_input("Tempo Líquido (min)", min_value=0, value=int(dur_val if pd.notnull(dur_val) else 0))
                        with c4:
                            new_certas = st.number_input("Acertos", min_value=0, value=int(extras.get('q_certas', 0)))
                            new_erradas = st.number_input("Erros", min_value=0, value=int(extras.get('q_erradas', 0)))
                        with c5:
                            old_fonte = extras.get('fonte_questoes', 'Não Informada')
                            idx_fonte = FONTES_QUESTOES.index(old_fonte) if old_fonte in FONTES_QUESTOES else 0
                            new_fonte = st.selectbox("Fonte das Questões", FONTES_QUESTOES, index=idx_fonte)
                    elif tipo_sessao_edit == "📚 Leitura / Prática":
                        new_ex = st.selectbox("Disciplina", DISCIPLINAS_ESTUDO, index=DISCIPLINAS_ESTUDO.index(row_data['exercicio']))
                        new_topicos = st.multiselect("Tópicos de estudo", TOPICOS_EDITAL.get(new_ex, ["Fundamentos"]), default=[x.strip() for x in extras.get('topico_edital', '').split(',') if x.strip() in TOPICOS_EDITAL.get(new_ex, [])], accept_new_options=True)
                        new_dur = st.number_input("Tempo de leitura ou prática (min)", min_value=0, value=int(row_data.get('duracao_min') or 0), key=f"reading_edit_duration_{id_real}")
                        new_vid = 0; new_certas = 0; new_erradas = 0; new_cartoes = 0; new_fonte = "Não Aplicável"
                        new_vid = 0; new_cartoes = 0

                elif is_treino:
                    idx_ex = TODOS_EXERCICIOS.index(row_data['exercicio']) if row_data['exercicio'] in TODOS_EXERCICIOS else 0
                    new_ex = st.selectbox("Exercício", TODOS_EXERCICIOS, index=idx_ex)
                    c3, c4, c5 = st.columns(3)
                    with c3:
                        ser_val = row_data.get('series', 0)
                        new_series = st.number_input("Séries", min_value=0, value=int(ser_val if pd.notnull(ser_val) else 0))
                        rep_val = row_data.get('repeticoes', 0)
                        new_reps = st.number_input("Repetições", min_value=0, value=int(rep_val if pd.notnull(rep_val) else 0))
                        car_val = row_data.get('carga_kg', 0.0)
                        new_carga = st.number_input("Carga (kg)", min_value=0.0, value=float(car_val if pd.notnull(car_val) else 0.0))
                    with c4:
                        new_iso = st.number_input("Isometria (seg)", min_value=0, value=int(extras.get('isometria_segundos', 0)))
                        desc_val = row_data.get('descanso_seg', 0)
                        new_desc = st.number_input("Descanso (seg)", min_value=0, value=int(desc_val if pd.notnull(desc_val) else 0))
                    with c5:
                        dur_val = row_data.get('duracao_min', 0)
                        if row_data['exercicio'] == "Subida Escada (Andares)":
                            old_seconds = timing.record_duration_seconds(row_data)
                            edit_minutes = st.number_input("Duração — minutos", min_value=0, max_value=1440, value=old_seconds // 60)
                            edit_seconds = st.number_input("Duração — segundos", min_value=0, max_value=59, value=old_seconds % 60)
                            new_exact_seconds = edit_minutes * 60 + edit_seconds
                            new_dur = (new_exact_seconds + 59) // 60
                        else:
                            new_dur = st.number_input("Duração Cardio (min)", min_value=0, value=int(dur_val if pd.notnull(dur_val) else 0))
                        dist_val = row_data.get('distancia_km', 0.0)
                        new_dist = st.number_input("Distância (km)", min_value=0.0, value=float(dist_val if pd.notnull(dist_val) else 0.0))
                    humores = ["Normal", "Motivado", "Desmotivado"]
                    old_humor = extras.get('humor', 'Normal')
                    new_humor = st.selectbox("Estado Mental", humores, index=humores.index(old_humor) if old_humor in humores else None,
                                             placeholder=f"Manter registro anterior ({old_humor})") or old_humor

                elif is_nutricao:
                    st.info("💡 Edite os alimentos listados abaixo (separados por vírgula).")
                    new_saudavel = st.text_area("Alimentação Saudável", value=str(row_data['alimentacao_saudavel']))
                    new_besteira = st.text_area("Junk Food (Besteirol)", value=str(row_data['alimentacao_besteirol']))

                elif is_peso:
                    peso_val = row_data.get('peso_corporal', 0.0)
                    new_peso = st.number_input("Peso Corporal (kg)", min_value=0.0, value=float(peso_val if pd.notnull(peso_val) else 0.0))

                submit_edit = st.form_submit_button("💾 Salvar Alterações", use_container_width=True)

            if submit_edit:
                update_data = { "data": str(new_date), "horario": str(new_time) }
                if is_estudo:
                    update_data["exercicio"] = new_ex
                    update_data["duracao_min"] = new_dur
                    if tipo_sessao_edit == "🃏 Revisão (Anki)": update_data["repeticoes"] = new_cartoes
                    else: update_data["repeticoes"] = new_certas + new_erradas
                    extras["topico_edital"] = ", ".join(new_topicos) if new_topicos else ("Revisão Espaçada" if tipo_sessao_edit == "🃏 Revisão (Anki)" else "Geral")
                    if GENERIC_ACCOUNT:
                        extras["tipo_sessao"] = "Leitura / Prática" if tipo_sessao_edit == "📚 Leitura / Prática" else tipo_sessao_edit
                    extras["q_certas"] = new_certas
                    extras["q_erradas"] = new_erradas
                    extras["tempo_video"] = new_vid
                    extras["fonte_questoes"] = new_fonte
                    update_data["dados_extras"] = extras
                elif is_treino:
                    update_data["exercicio"] = new_ex
                    update_data["grupo_muscular"] = next((g for g, l in EXERCICIOS_PRESETADOS.items() if new_ex in l), "Outro")
                    update_data["series"] = new_series
                    update_data["repeticoes"] = new_reps
                    update_data["carga_kg"] = new_carga
                    update_data["descanso_seg"] = new_desc
                    update_data["duracao_min"] = new_dur
                    update_data["distancia_km"] = new_dist
                    if row_data['exercicio'] == "Subida Escada (Andares)":
                        try:
                            timing.duration_minutes(new_exact_seconds)
                        except ValueError as error:
                            st.error(str(error)); st.stop()
                        extras["tempo_treino_segundos"] = new_exact_seconds
                        extras["origem_tempo_treino"] = "manual"
                    extras["isometria_segundos"] = new_iso
                    extras["humor"] = new_humor
                    update_data["dados_extras"] = extras
                elif is_nutricao:
                    update_data["alimentacao_saudavel"] = new_saudavel
                    update_data["alimentacao_besteirol"] = new_besteira
                elif is_peso:
                    update_data["peso_corporal"] = new_peso

                supabase.table(ACTIVITY_TABLE).update(update_data).eq("id", id_real).execute()
                st.session_state.pop(f"manage_selected_{pagina}", None)
                st.session_state["solem_feedback"] = "Registro atualizado. Seu progresso foi recalculado."
                st.rerun()
            if pagina != "Configurações":
                if st.button("Cancelar edição", key=f"manage_close_{pagina}_{id_real}"):
                    dismiss_record_editor()
                    st.rerun()

        if pagina == "Configurações":
            render_record_editor()
        else:
            # A modal keeps the selected session visible, even with 20 history cards.
            st.dialog("Editar registro", width="large", on_dismiss=dismiss_record_editor)(render_record_editor)()

        if pagina == "Configurações":
            st.write("---")
            with st.container(border=True):
                st.markdown("#### Excluir registro")
                st.warning("A exclusão é permanente e recalcula o progresso associado a esta atividade.")
                confirmed = st.checkbox("Confirmo que quero excluir este registro permanentemente", key=f"confirm_legacy_{id_real}")
                if st.button("Excluir registro permanentemente", disabled=not confirmed, type="primary", use_container_width=True):
                    supabase.table(ACTIVITY_TABLE).delete().eq("id", id_real).execute()
                    st.session_state["solem_feedback"] = "Registro excluído. Seu histórico foi atualizado."
                    st.rerun()
    else: st.info("Seu histórico ainda está vazio. Registre uma atividade para começar sua jornada.")
