-- Rol que solo puede leer, para que Claude consulte la base local por MCP.
-- La garantía es este rol, no lo que diga el prompt.
--
-- Se ejecuta a mano con psql, una sola vez, conectado a la base que se va a leer y con el mismo
-- usuario que ejecuta las migraciones. El nombre del rol, la base y la contraseña son variables
-- (ro_role, ro_database y ro_password): la contraseña no se escribe en ningún fichero versionado.
-- El comando completo está en docs/guias/desarrollo.md.

CREATE ROLE :"ro_role" LOGIN PASSWORD :'ro_password';
GRANT CONNECT ON DATABASE :"ro_database" TO :"ro_role";
GRANT USAGE ON SCHEMA public TO :"ro_role";
GRANT SELECT ON ALL TABLES IN SCHEMA public TO :"ro_role";

-- Las tablas que cree después este mismo usuario también se podrán leer. Sin esta línea, el rol
-- perdería el acceso al deshacer y volver a aplicar las migraciones.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO :"ro_role";
