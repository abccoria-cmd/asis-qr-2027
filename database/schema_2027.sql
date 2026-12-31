CREATE TABLE DOCENTE (
    id_docente SERIAL PRIMARY KEY,
    nombre_completo VARCHAR(150) NOT NULL,
    pin_acceso VARCHAR(255) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE MATERIA (
    id_materia SERIAL PRIMARY KEY,
    nombre_materia VARCHAR(120) NOT NULL,
    id_docente INTEGER NOT NULL REFERENCES DOCENTE(id_docente),
    hora_cierre TIME NOT NULL DEFAULT '14:00:00',
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE ESTUDIANTE (
    id_estudiante SERIAL PRIMARY KEY,
    id_materia INTEGER NOT NULL REFERENCES MATERIA(id_materia),
    nro_lista INTEGER NOT NULL,
    ap_paterno VARCHAR(100) NOT NULL,
    ap_materno VARCHAR(100),
    nombres VARCHAR(120) NOT NULL,
    codigo_qr VARCHAR(120) NOT NULL UNIQUE,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_estudiante_materia_nro UNIQUE (id_materia, nro_lista)
);

CREATE TABLE ASISTENCIA (
    id_asistencia SERIAL PRIMARY KEY,
    id_estudiante INTEGER NOT NULL REFERENCES ESTUDIANTE(id_estudiante),
    id_materia INTEGER NOT NULL REFERENCES MATERIA(id_materia),
    dia DATE NOT NULL,
    hora TIME,
    estado VARCHAR(12) NOT NULL CHECK (estado IN ('ASISTIO', 'PERMISO', 'FALTA')),
    observacion VARCHAR(255),
    cerrado BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_asistencia_alumno_materia_dia UNIQUE (id_estudiante, id_materia, dia)
);

CREATE TABLE REGISTRO_CAMARA (
    id_registro SERIAL PRIMARY KEY,
    id_docente INTEGER NOT NULL REFERENCES DOCENTE(id_docente),
    id_materia INTEGER NOT NULL REFERENCES MATERIA(id_materia),
    dia DATE NOT NULL DEFAULT CURRENT_DATE,
    hora_inicio TIME NOT NULL DEFAULT CURRENT_TIME
);
