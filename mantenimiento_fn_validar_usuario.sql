-- Haz un respaldo de bdempresa antes de ejecutar esta migracion.
-- Convierte las contrasenas actuales en texto plano a hashes bcrypt de pgcrypto.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA mantenimiento;

ALTER TABLE mantenimiento.usuario
    ALTER COLUMN password TYPE character varying(255);

UPDATE mantenimiento.usuario
SET password = mantenimiento.crypt(password, mantenimiento.gen_salt('bf', 12))
WHERE NOT (
    length(password) = 60
    AND left(password, 4) IN ('$2a$', '$2b$', '$2y$')
);

CREATE OR REPLACE FUNCTION mantenimiento.fn_validar_usuario(
    p_nickname character varying,
    p_password character varying
)
RETURNS TABLE (
    nickname character varying(15),
    nombre character varying(80)
)
LANGUAGE plpgsql
COST 100
VOLATILE
PARALLEL UNSAFE
ROWS 1
AS $BODY$
BEGIN
    IF p_nickname IS NULL
       OR p_nickname = ''
       OR p_password IS NULL
       OR p_password = '' THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT u.nickname, u.nombre
    FROM mantenimiento.usuario AS u
    WHERE u.nickname = p_nickname
      AND u.password = mantenimiento.crypt(p_password, u.password);
END;
$BODY$;

ALTER FUNCTION mantenimiento.fn_validar_usuario(
    character varying,
    character varying
) OWNER TO postgres;

COMMIT;

-- Pruebas
SELECT *
FROM mantenimiento.fn_validar_usuario('admin', 'admin');

SELECT *
FROM mantenimiento.fn_validar_usuario('admin', 'admin1');
