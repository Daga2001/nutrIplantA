-- Run explicitly as the migration owner with existing NON-OWNER, NOINHERIT,
-- NOSUPERUSER runtime roles. This does not create users, secrets, or migrate data.
-- psql -v auth_producer_role=<approved-role> -v notification_worker_role=<approved-role> -f ...
GRANT USAGE ON SCHEMA procrastinate TO :"auth_producer_role";
GRANT INSERT ON procrastinate.procrastinate_jobs, procrastinate.procrastinate_events TO :"auth_producer_role";
GRANT SELECT (id) ON procrastinate.procrastinate_jobs TO :"auth_producer_role";
GRANT USAGE ON SEQUENCE procrastinate.procrastinate_jobs_id_seq, procrastinate.procrastinate_events_id_seq TO :"auth_producer_role";
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate TO :"auth_producer_role";

GRANT USAGE ON SCHEMA auth, procrastinate TO :"notification_worker_role";
GRANT SELECT (id, full_name, email, role, status, created_at) ON auth.users TO :"notification_worker_role";
-- HU_NTP_42: el worker lee la decisión para enviar C-W03 o C-W04.
GRANT SELECT (id, user_id, decision, reason, decided_at) ON auth.account_decisions TO :"notification_worker_role";
GRANT SELECT, UPDATE ON procrastinate.procrastinate_jobs TO :"notification_worker_role";
GRANT SELECT, INSERT ON procrastinate.procrastinate_events TO :"notification_worker_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON procrastinate.procrastinate_workers TO :"notification_worker_role";
GRANT USAGE ON ALL SEQUENCES IN SCHEMA procrastinate TO :"notification_worker_role";
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate TO :"notification_worker_role";
-- Deliberately no SELECT password_hash / username, auth writes, or queue INSERT
-- for the worker; no queue UPDATE/DELETE for the registration producer.
-- Procrastinate3.12.0 functions are SECURITY INVOKER: table grants remain decisive.
