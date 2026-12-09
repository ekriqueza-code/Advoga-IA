from fastapi.testclient import TestClient
from api.main import app
from authentication.security import encrypt_sensitive_data, decrypt_sensitive_data, hash_password, verify_password
from document_processing.extractor import extract_legal_entities
from machine_learning.legal_ml import classifier_instance

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_lgpd_encryption_roundtrip():
    cpf = "123.456.789-00"
    encrypted = encrypt_sensitive_data(cpf)
    assert encrypted != cpf
    assert decrypt_sensitive_data(encrypted) == cpf

def test_password_hashing():
    pw = "Juris@2026"
    hashed = hash_password(pw)
    assert verify_password(pw, hashed) is True
    assert verify_password("SenhaErrada", hashed) is False

def test_legal_entity_extraction():
    text = "Conforme contrato assinado em 15/03/2025 no valor de R$ 45.000,00 nos termos do Art. 927 do CC."
    entities = extract_legal_entities(text)
    assert "15/03/2025" in entities["datas_identificadas"]
    assert "R$ 45.000,00" in entities["valores_monetarios"]

def test_ml_document_classifier():
    res = classifier_instance.predict_category("Ante o exposto julgo procedente o pedido condenando o réu ao pagamento.")
    assert res["predicted_type"] == "Sentença"
    assert res["confidence"] > 0.2