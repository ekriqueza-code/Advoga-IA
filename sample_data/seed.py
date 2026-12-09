import random
from datetime import datetime, timedelta, timezone
from faker import Faker
from database.connection import SessionLocal, init_db
from database.models import (
    Tenant, User, UserRole, Client, Case, CaseStatus,
    DeadlineTask, ItemType, ItemStatus, AuditLog
)
from authentication.security import hash_password, encrypt_sensitive_data

fake = Faker("pt_BR")

def run_seed():
    print("Inicializando tabelas e extensão pgvector...")
    init_db()
    db = SessionLocal()

    try:
        if db.query(Tenant).first():
            print("Banco já populado. Abortando seed para evitar duplicidade.")
            return

        # 1. Criar Escritório (Tenant)
        tenant = Tenant(
            name="Silva, Mendes & Associados Advocacia",
            cnpj="12.345.678/0001-99"
        )
        db.add(tenant)
        db.flush()

        # 2. Criar Usuários com diferentes níveis de acesso (Senha padrão: Juris@2026)
        default_pw = hash_password("Juris@2026")
        users_data = [
            ("Dra. Helena Silva", "helena@jurismind.ai", "OAB/SP 110.220", UserRole.ADMIN),
            ("Dr. Carlos Mendes", "carlos@jurismind.ai", "OAB/SP 220.330", UserRole.SENIOR_LAWYER),
            ("Dra. Mariana Costa", "mariana@jurismind.ai", "OAB/SP 330.440", UserRole.LAWYER),
            ("Lucas Oliveira", "lucas.estagio@jurismind.ai", "OAB/SP 99.111-E", UserRole.INTERN),
        ]
        users = []
        for name, email, oab, role in users_data:
            u = User(
                tenant_id=tenant.id,
                name=name,
                email=email,
                oab_number=oab,
                password_hash=default_pw,
                role=role
            )
            db.add(u)
            users.append(u)
        db.flush()

        # 3. Criar Clientes Fictícios (com criptografia LGPD)
        clients = []
        for i in range(15):
            is_pj = i % 2 == 0
            c = Client(
                tenant_id=tenant.id,
                name=fake.company() if is_pj else fake.name(),
                person_type="PJ" if is_pj else "PF",
                encrypted_tax_id=encrypt_sensitive_data(fake.cnpj() if is_pj else fake.cpf()),
                encrypted_contact=encrypt_sensitive_data(fake.email()),
                notes="Cliente fictício gerado para validação de ambiente."
            )
            db.add(c)
            clients.append(c)
        db.flush()

        # 4. Criar 40 Processos Fictícios para alimentar Dashboard e Modelos de ML
        categories = ["Trabalhista", "Cível", "Tributário", "Empresarial", "Consumidor"]
        courts = ["TJSP - 4ª Vara Cível", "TRT-2 - 12ª Vara do Trabalho", "TRF-3 - 2ª Vara Federal", "TJRJ - 1ª Vara Empresarial"]
        statuses = [CaseStatus.ACTIVE, CaseStatus.ACTIVE, CaseStatus.ACTIVE, CaseStatus.CLOSED, CaseStatus.SUSPENDED]

        cases = []
        for i in range(40):
            cat = random.choice(categories)
            status = random.choice(statuses)
            created_offset = random.randint(1, 360)
            case = Case(
                tenant_id=tenant.id,
                client_id=random.choice(clients).id,
                responsible_id=random.choice(users[:3]).id,
                case_number=f"{random.randint(1000000, 9999999)}-{random.randint(10, 99)}.2025.8.26.{random.randint(100, 999):04d}",
                title=f"Ação {cat} - {fake.bs().capitalize()}",
                category=cat,
                court=random.choice(courts),
                claim_value=round(random.uniform(15000.0, 850000.0), 2),
                status=status,
                is_confidential=(i % 7 == 0),  # Alguns processos marcados como sigilosos
                description=f"Demanda fictícia na área {cat} envolvendo revisão contratual e obrigações legais.",
                created_at=datetime.now(timezone.utc) - timedelta(days=created_offset)
            )
            db.add(case)
            cases.append(case)
        db.flush()

        # 5. Criar Prazos e Tarefas (Incluindo sugestões da IA pendentes de validação)
        task_titles = [
            ("Protocolar Contestação", ItemType.DEADLINE, False, ItemStatus.OPEN),
            ("Apresentar Réplica à Contestação", ItemType.DEADLINE, False, ItemStatus.IN_PROGRESS),
            ("Data identificada em intimação (Validar)", ItemType.DEADLINE, True, ItemStatus.PENDING_VALIDATION),
            ("Revisar cálculos trabalhistas", ItemType.TASK, False, ItemStatus.OPEN),
            ("Interpor Recurso de Apelação", ItemType.DEADLINE, False, ItemStatus.COMPLETED),
        ]

        for idx, case in enumerate(cases[:25]):
            title, itype, ai_sug, st = random.choice(task_titles)
            days_delta = random.randint(-5, 20)
            dt = DeadlineTask(
                tenant_id=tenant.id,
                case_id=case.id,
                assigned_to=random.choice(users).id,
                title=f"{title} ({case.category})",
                description="Atividade vinculada ao acompanhamento processual.",
                item_type=itype,
                due_date=datetime.now(timezone.utc) + timedelta(days=days_delta),
                status=st,
                ai_suggested=ai_sug,
                validated_by=None if ai_sug else users[0].id,
                validated_at=None if ai_sug else datetime.now(timezone.utc)
            )
            db.add(dt)

        # 6. Log inicial de auditoria
        db.add(AuditLog(
            tenant_id=tenant.id,
            user_id=users[0].id,
            action="SYSTEM_SEED",
            resource_type="DATABASE",
            details={"message": "Ambiente inicializado com dados fictícios."}
        ))

        db.commit()
        print("Seed concluído com sucesso!")
        print("Credenciais de teste (Senha: Juris@2026):")
        print(" - Admin: helena@jurismind.ai")
        print(" - Sênior: carlos@jurismind.ai")
        print(" - Advogada: mariana@jurismind.ai")
        print(" - Estagiário: lucas.estagio@jurismind.ai")

    except Exception as e:
        db.rollback()
        print(f"Erro ao executar seed: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    run_seed()