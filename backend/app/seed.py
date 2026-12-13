import os
from sqlalchemy import select
from app.core.database import Base,engine,SessionLocal
from app.core.security import hash_password
from app.models import User,TrustedContact,ConsentPolicy

DEMO=[
 ('Andrés Demo','andres@example.com','DEMO_ANDRES_PASSWORD','ADMIN',False),
 ('Mamá Demo','mama@example.com','DEMO_MAMA_PASSWORD','USER',True),
 ('Amiga Demo','amiga@example.com','DEMO_AMIGA_PASSWORD','USER',True),
 ('Vecino Demo','vecino@example.com','DEMO_VECINO_PASSWORD','USER',True),
]

def run():
    from app.core.config import settings
    if settings.is_production:
        raise RuntimeError("Los usuarios demo no se pueden crear en producción")
    Base.metadata.create_all(bind=engine)
    db=SessionLocal()
    try:
        users={}
        for name,email,password_var,role,community in DEMO:
            pw = os.environ.get(password_var, "")
            if len(pw) < 16:
                raise RuntimeError(f"Configure {password_var} con al menos 16 caracteres")
            u=db.scalar(select(User).where(User.email==email))
            if not u:
                u=User(full_name=name,email=email,password_hash=hash_password(pw),role=role,community_opt_in=community)
                db.add(u);db.flush()
                db.add(ConsentPolicy(user_id=u.id,quorum_required=2,allow_exact_location=True,allow_coarse_location=True,
                                     allow_community_check=(email=='andres@example.com'),release_after_quorum=True,
                                     release_on_official_event_no_response=True,access_ttl_minutes=60))
            else:
                u.role=role;u.community_opt_in=community
                u.password_hash=hash_password(pw)
            users[email]=u
        owner=users['andres@example.com']
        for email,name in [('mama@example.com','Mamá Demo'),('amiga@example.com','Amiga Demo')]:
            target=users[email]
            existing=db.scalar(select(TrustedContact).where(TrustedContact.owner_user_id==owner.id,TrustedContact.contact_email==email))
            if not existing:
                db.add(TrustedContact(owner_user_id=owner.id,contact_user_id=target.id,contact_name=name,contact_email=email,status='ACCEPTED',can_receive_sos=True,can_view_checkpoint=True,can_request_welfare=True))
        db.commit()
        print('Seed completado. Usuarios demo:')
        for _,email,_,role,_ in DEMO:print(f'  {email} [{role}]')
    finally:db.close()

if __name__=='__main__':run()
