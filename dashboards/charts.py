import plotly.express as px
import plotly.graph_objects as go

NAVY_PALETTE = ["#0F2537", "#1E4363", "#2F6690", "#4A89B8", "#7FB3D5", "#A9CCE3"]

def plot_cases_by_category(category_dict: dict):
    if not category_dict:
        return go.Figure()
    fig = px.bar(
        x=list(category_dict.keys()),
        y=list(category_dict.values()),
        labels={"x": "Área Jurídica", "y": "Quantidade de Processos"},
        title="Processos por Categoria Jurídica",
        color=list(category_dict.keys()),
        color_discrete_sequence=NAVY_PALETTE
    )
    fig.update_layout(showlegend=False, plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=45, b=20, l=20, r=20))
    return fig

def plot_cases_by_status(status_dict: dict):
    if not status_dict:
        return go.Figure()
    fig = px.pie(
        names=list(status_dict.keys()),
        values=list(status_dict.values()),
        hole=0.48,
        title="Distribuição por Status Processual",
        color_discrete_sequence=NAVY_PALETTE
    )
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=45, b=20, l=20, r=20))
    return fig

def plot_monthly_trend(monthly_dict: dict):
    if not monthly_dict:
        return go.Figure()
    fig = px.line(
        x=list(monthly_dict.keys()),
        y=list(monthly_dict.values()),
        markers=True,
        labels={"x": "Mês", "y": "Novos Processos"},
        title="Evolução Mensal de Entrada de Processos",
        color_discrete_sequence=["#0F2537"]
    )
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", margin=dict(t=45, b=20, l=20, r=20))
    return fig