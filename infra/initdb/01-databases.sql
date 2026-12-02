-- Bases de datos de pruebas, aparte de la de desarrollo (tallerbot).
-- Los scripts de initdb solo se ejecutan al crear el volumen: en un contenedor que ya existe,
-- lánzalo a mano una vez, conectado a la base postgres.

CREATE DATABASE tallerbot_test;              -- tests de integración
CREATE DATABASE tallerbot_test_migrations;   -- tests que deshacen y rehacen las migraciones
