from typing import List, Dict, Any
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.cluster import KMeans

class LegalDocumentClassifier:
    """Classificador automático de peças jurídicas baseado em TF-IDF + Regressão Logística."""

    def __init__(self):
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=1500)
        self.model = LogisticRegression(max_iter=500)
        self._train_base_model()

    def _train_base_model(self):
        # Corpus sintético de referência jurídica brasileira para bootstrap imediato
        samples = [
            ("Excelentíssimo Senhor Doutor Juiz de Direito vem propor ação de indenização dos fatos e do direito requer citação", "Petição Inicial"),
            ("vem respeitosamente à presença de Vossa Excelência apresentar contestação preliminar de mérito improcedência dos pedidos", "Contestação"),
            ("Vistos etc. Trata-se de ação ordinária. Ante o exposto julgo procedente o pedido condenando o réu ao pagamento", "Sentença"),
            ("Pelo presente instrumento particular de prestação de serviços advocatícios honorários cláusula primeira foro", "Contrato"),
            ("Outorgante outorgado poderes ad judicia et extra para representar em juízo ou fora dele substabelecimento", "Procuração"),
            ("Interpõe recurso de apelação contra sentença de fls requerendo reforma integral da decisão pelo Tribunal", "Recurso"),
        ]
        texts = [s[0] for s in samples]
        labels = [s[1] for s in samples]
        X = self.vectorizer.fit_transform(texts)
        self.model.fit(X, labels)

    def predict_category(self, text: str) -> Dict[str, Any]:
        if not text or len(text.strip()) < 15:
            return {"predicted_type": "Não Classificado", "confidence": 0.0}
        X_test = self.vectorizer.transform([text])
        probs = self.model.predict_proba(X_test)[0]
        best_idx = int(np.argmax(probs))
        return {
            "predicted_type": str(self.model.classes_[best_idx]),
            "confidence": round(float(probs[best_idx]), 4)
        }

def cluster_similar_cases(cases_data: List[Dict[str, Any]], n_clusters: int = 3) -> List[Dict[str, Any]]:
    """Agrupa processos semelhantes usando K-Means sobre título, categoria e descrição."""
    if len(cases_data) < n_clusters:
        for c in cases_data:
            c["cluster_group"] = "Grupo Único"
        return cases_data

    corpus = [f"{c['category']} {c['title']} {c.get('description', '')}" for c in cases_data]
    vec = TfidfVectorizer(max_features=500)
    X = vec.fit_transform(corpus)

    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init="auto")
    clusters = kmeans.fit_predict(X)

    for idx, c in enumerate(cases_data):
        c["cluster_group"] = f"Cluster {int(clusters[idx]) + 1}"
    return cases_data

classifier_instance = LegalDocumentClassifier()