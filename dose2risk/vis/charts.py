import os
import logging
import re
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Configurar backend não-interativo para servidor
matplotlib.use('Agg')

class RiskChartGenerator:
    """
    Gerador de gráficos para visualização de riscos radiológicos (ERR).
    Gera plots log-lineares similares aos relatórios BEIR/NUREG.
    """
    
    def __init__(self, output_folder: str):
        self.output_folder = output_folder
        self.charts_folder = os.path.join(output_folder, "charts")
        os.makedirs(self.charts_folder, exist_ok=True)
        
        # Estilo "Acadêmico"
        self.markers = {
            'A': 'o', # Círculo
            'B': 's', # Quadrado
            'C': '^', # Triângulo cima
            'D': 'v', # Triângulo baixo
            'E': 'D', # Diamante
            'F': 'P'  # Plus/Pentagon
        }
        # Paleta "Laboratório Digital" (Slate e Sky Blue)
        self.colors = {
            'A': '#0f172a', # Slate 900
            'B': '#1e293b', # Slate 800
            'C': '#334155', # Slate 700
            'D': '#0284c7', # Sky 600
            'E': '#0ea5e9', # Sky 500
            'F': '#38bdf8'  # Sky 400
        }

    def generate_plots(self, df: pd.DataFrame):
        """
        Gera gráficos para cada linha do DataFrame (Combinação Órgão + Sexo).
        
        Espera um DataFrame no formato "wide" produzido pelo RiskCalculator:
        ERR_A_0.03, ERR_A_0.1, ... 
        """
        logging.info("Iniciando geração de gráficos de risco...")
        
        # Identificar colunas de risco e extrair metadados
        # Padrão esperado: {RISK}_{CLASS}_{DISTANCE} ex: ERR_A_0.03
        dist_cols = [c for c in df.columns if c.startswith('ERR_')]
        
        if not dist_cols:
            logging.warning("Nenhuma coluna de risco (ERR) encontrada para plotagem.")
            return

        # Iterar por cada "Cenário Biológico" (Linha do CSV)
        count = 0
        for idx, row in df.iterrows():
            try:
                self._plot_row(row)
                count += 1
            except Exception as e:
                logging.error(f"Erro ao plotar linha {idx}: {e}")
        
        logging.info(f"Geração de gráficos concluída. {count} figuras geradas.")

    def _plot_row(self, row: pd.Series):
        """Processa uma única linha e gera o gráfico ERR."""
        organ = row.get('hotspot_organ', 'unknown')
        sex = row.get('sex', 'unknown')
        age_at_exposure = row.get('age_at_exposure', 'N/A')
        
        # Estrutura para armazenar dados extraídos
        # data[RiskType][StabilityClass] = [(Distance, Value), ...]
        data = {'ERR': {}}
        
        # Parsing das colunas
        for col_name, val in row.items():
            # Tenta casar com padrão TYPE_CLASS_DISTANCE
            # Regex: (ERR|LAR)_([A-F])_([0-9.]+)
            match = re.match(r'^(ERR)_([A-Z])_([0-9.]+)$', str(col_name))
            if match:
                r_type, s_class, dist_str = match.groups()
                
                # Ignorar valores N/A ou inválidos
                try:
                    val_float = float(val)
                    dist_float = float(dist_str)
                    
                    if np.isnan(val_float) or val_float <= 0:
                        continue
                        
                    if s_class not in data[r_type]:
                        data[r_type][s_class] = []
                    
                    data[r_type][s_class].append((dist_float, val_float))
                    
                except (ValueError, TypeError):
                    continue

        # Gerar Plot ERR
        if data['ERR']:
            self._create_figure(data['ERR'], 'ERR', organ, sex, age_at_exposure)

    def _create_figure(self, class_data: dict, risk_type: str, organ: str, sex: str, age: str):
        """
        Cria e salva a figura usando Matplotlib.
        """
        fig, ax = plt.subplots(figsize=(8, 6))
        
        # Plotar cada Classe de Estabilidade
        # Ordenar classes para legenda consistente
        for s_class in sorted(class_data.keys()):
            points = sorted(class_data[s_class], key=lambda x: x[0]) # Ordenar por distância
            if not points:
                continue
                
            x_vals = [p[0] for p in points]
            y_vals = [p[1] for p in points]
            
            # Estilo modernizado com a paleta do sistema
            color = self.colors.get(s_class, 'black')
            marker = self.markers.get(s_class, 'o')
            
            if s_class == 'F':
                ax.plot(x_vals, y_vals, label=s_class, marker='o', linestyle='-', 
                        markeredgecolor=color, markerfacecolor='white', markersize=8, linewidth=1, alpha=0.9)
            else:
                ax.plot(x_vals, y_vals, label=s_class, marker=marker, linestyle='-', 
                        color=color, markersize=8, linewidth=1, alpha=0.9)

        # Configurações de Eixo estilo Científico Moderno
        ax.set_yscale('log')
        ax.set_xlabel('Distância (km)', fontsize=12, fontweight='500')
        
        label_sexo = "masculino" if sex == 'male' else "feminino"
        # O ERR (Excess Relative Risk) é adimensional (proporcional à dose)
        unidade_y = "[adimensional]" 
        
        # Traduzindo órgãos comuns para PT-BR se possível (simplificado para este contexto)
        traducao_orgao = {
            'leukemia': 'leucemia',
            'lung': 'pulmão',
            'breast': 'mama',
            'thyroid': 'tireoide',
            'stomach': 'estômago',
            'colon': 'cólon',
            'skin': 'pele'
        }
        nome_orgao = traducao_orgao.get(organ.lower(), organ)

        ax.set_ylabel(f'{risk_type} - {nome_orgao} ({age} anos, {label_sexo})', fontsize=10, fontweight='500')
        
        # Grade mais sutil
        ax.grid(True, which="both", ls="-", color='#e2e8f0', alpha=0.5)
        ax.set_facecolor('#f8fafc') # Slate 50
        
        # Legenda
        ax.legend(title="Classe de Estabilidade", bbox_to_anchor=(1.05, 1), loc='upper left', frameon=False)
        
        # Ajuste de Layout
        plt.tight_layout()
        
        # Salvar
        safe_organ = str(organ).replace(' ', '_').replace('/', '_')
        filename = f"{risk_type}_{safe_organ}_{sex}_{age}y.png"
        filepath = os.path.join(self.charts_folder, filename)
        
        plt.savefig(filepath, dpi=300, bbox_inches='tight')
        plt.close(fig)
