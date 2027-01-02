import os
import secrets
from datetime import date, datetime, time
from io import BytesIO
from typing import Optional
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row
import qrcode
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

DATABASE_URL = os.getenv("DATABASE_URL", "")

app = FastAPI(title="ASIS QR 2027 API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn():
    if not DATABASE_URL:
        raise HTTPException(status_code=500, detail="DATABASE_URL NO CONFIGURADA")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def to_upper(value: Optional[str]) -> str:
    return (value or "").strip().upper()


@app.get("/health")
def health():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            row = cur.fetchone()
    return {"status": "OK", "db": row["ok"]}


@app.post("/docentes")
def crear_docente(data: dict):
    nombre = to_upper(data.get("nombre_completo") or data.get("NOMBRE"))
    pin = str(data.get("pin_acceso") or data.get("PIN") or "").strip()
    if not nombre or not pin:
        raise HTTPException(status_code=400, detail="NOMBRE Y PIN REQUERIDOS")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO docente (nombre_completo, pin_acceso, activo)
                VALUES (%s, %s, TRUE)
                RETURNING id_docente, nombre_completo, activo
                """,
                (nombre, pin),
            )
            docente = cur.fetchone()
        conn.commit()
    return docente


@app.delete("/docentes/{id_docente}")
def eliminar_docente(id_docente: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE docente
                SET activo = FALSE
                WHERE id_docente = %s AND activo = TRUE
                RETURNING id_docente, activo
                """,
                (id_docente,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="DOCENTE NO ENCONTRADO")
        conn.commit()
    return {"eliminado": True, "id_docente": row["id_docente"]}


@app.get("/materias")
def listar_materias():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_materia, nombre_materia, id_docente, hora_cierre, activo
                FROM materia
                WHERE activo = TRUE
                ORDER BY id_materia ASC
                """
            )
            return cur.fetchall()


@app.post("/materias")
def crear_materia(data: dict):
    nombre = to_upper(data.get("nombre_materia"))
    id_docente = data.get("id_docente")
    hora_cierre = str(data.get("hora_cierre", "14:00:00")).strip()
    if not nombre or not id_docente:
        raise HTTPException(status_code=400, detail="MATERIA Y DOCENTE REQUERIDOS")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO materia (nombre_materia, id_docente, hora_cierre, activo)
                VALUES (%s, %s, %s::time, TRUE)
                RETURNING id_materia, nombre_materia, id_docente, hora_cierre, activo
                """,
                (nombre, int(id_docente), hora_cierre),
            )
            materia = cur.fetchone()
        conn.commit()
    return materia


@app.delete("/materias/{id_materia}")
def eliminar_materia(id_materia: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE materia
                SET activo = FALSE
                WHERE id_materia = %s AND activo = TRUE
                RETURNING id_materia, activo
                """,
                (id_materia,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="MATERIA NO ENCONTRADA")
        conn.commit()
    return {"eliminado": True, "id_materia": row["id_materia"]}


@app.post("/estudiantes")
def crear_estudiante(data: dict):
    id_materia = data.get("id_materia")
    nro_lista = data.get("nro_lista")
    ap_paterno = to_upper(data.get("ap_paterno"))
    ap_materno = to_upper(data.get("ap_materno"))
    nombres = to_upper(data.get("nombres"))

    if not id_materia or not nro_lista or not ap_paterno or not nombres:
        raise HTTPException(status_code=400, detail="DATOS INCOMPLETOS")

    codigo_qr = f"QR2027-{secrets.token_hex(8).upper()}"

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO estudiante (
                    id_materia, nro_lista, ap_paterno, ap_materno, nombres, codigo_qr, activo
                )
                VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                RETURNING id_estudiante, id_materia, nro_lista, ap_paterno, ap_materno, nombres, codigo_qr, activo
                """,
                (int(id_materia), int(nro_lista), ap_paterno, ap_materno or None, nombres, codigo_qr),
            )
            estudiante = cur.fetchone()
        conn.commit()
    return estudiante


@app.delete("/estudiantes/{id_estudiante}")
def eliminar_estudiante(id_estudiante: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE estudiante
                SET activo = FALSE
                WHERE id_estudiante = %s AND activo = TRUE
                RETURNING id_estudiante, activo
                """,
                (id_estudiante,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="ESTUDIANTE NO ENCONTRADO")
        conn.commit()
    return {"eliminado": True, "id_estudiante": row["id_estudiante"]}


@app.get("/estudiantes/{id_estudiante}/qr.png")
def qr_estudiante(id_estudiante: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT codigo_qr FROM estudiante WHERE id_estudiante = %s AND activo = TRUE",
                (id_estudiante,),
            )
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="ESTUDIANTE NO ENCONTRADO")

    img = qrcode.make(row["codigo_qr"])
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@app.post("/asistencia/escanear")
def escanear_qr(data: dict):
    codigo_qr = to_upper(data.get("codigo_qr"))
    if not codigo_qr:
        raise HTTPException(status_code=400, detail="CODIGO_QR REQUERIDO")

    ahora_bo = datetime.now(ZoneInfo("America/La_Paz"))
    fecha_str = str(data.get("fecha_local") or "").strip()
    hora_str = str(data.get("hora_local") or "").strip()

    try:
        hoy = date.fromisoformat(fecha_str) if fecha_str else ahora_bo.date()
    except ValueError:
        hoy = ahora_bo.date()

    try:
        hora_actual = (
            time.fromisoformat(hora_str[:8]).replace(microsecond=0)
            if hora_str
            else ahora_bo.time().replace(microsecond=0)
        )
    except ValueError:
        hora_actual = ahora_bo.time().replace(microsecond=0)

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.id_estudiante, e.id_materia, e.ap_paterno, e.ap_materno, e.nombres, m.hora_cierre
                FROM estudiante e
                JOIN materia m ON m.id_materia = e.id_materia
                WHERE e.codigo_qr = %s AND e.activo = TRUE
                """,
                (codigo_qr,),
            )
            est = cur.fetchone()
            if not est:
                raise HTTPException(status_code=404, detail="QR NO VALIDO")

            estado = "FALTA" if hora_actual > est["hora_cierre"] else "ASISTIO"
            cur.execute(
                """
                INSERT INTO asistencia (id_estudiante, id_materia, dia, hora, estado, cerrado)
                VALUES (%s, %s, %s, %s, %s, FALSE)
                ON CONFLICT (id_estudiante, id_materia, dia)
                DO UPDATE SET hora = EXCLUDED.hora, estado = EXCLUDED.estado
                RETURNING id_asistencia, id_estudiante, id_materia, dia, hora, estado, cerrado
                """,
                (est["id_estudiante"], est["id_materia"], hoy, hora_actual, estado),
            )
            registro = cur.fetchone()
        conn.commit()
    return {"estudiante": est, "asistencia": registro}


@app.get("/asistencia/diaria")
def asistencia_diaria(id_materia: int = Query(...), dia: Optional[str] = Query(None)):
    try:
        dia_obj = date.fromisoformat(dia) if dia else date.today()
    except ValueError:
        raise HTTPException(status_code=400, detail="FORMATO DE FECHA INVALIDO")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.id_estudiante, e.nro_lista, e.ap_paterno, e.ap_materno, e.nombres,
                       COALESCE(a.estado, 'FALTA') AS estado, a.hora
                FROM estudiante e
                LEFT JOIN asistencia a
                  ON a.id_estudiante = e.id_estudiante
                 AND a.id_materia = e.id_materia
                 AND a.dia = %s
                WHERE e.id_materia = %s AND e.activo = TRUE
                ORDER BY e.nro_lista ASC
                """,
                (dia_obj, id_materia),
            )
            filas = cur.fetchall()

    for f in filas:
        if f["hora"] is not None:
            f["hora"] = str(f["hora"])[:8]
    return filas


@app.get("/asistencia/mensual")
def asistencia_mensual(id_materia: int = Query(...), mes: str = Query(...)):
    try:
        anio, m = map(int, mes.split("-"))
        inicio = date(anio, m, 1)
        fin = date(anio + 1, 1, 1) if m == 12 else date(anio, m + 1, 1)
    except Exception:
        raise HTTPException(status_code=400, detail="FORMATO DE MES INVALIDO (YYYY-MM)")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    e.id_estudiante,
                    e.nro_lista,
                    e.ap_paterno,
                    e.ap_materno,
                    e.nombres,
                    COUNT(*) FILTER (WHERE a.estado = 'ASISTIO') AS asistio,
                    COUNT(*) FILTER (WHERE a.estado = 'PERMISO') AS permiso,
                    COUNT(*) FILTER (WHERE a.estado = 'FALTA') AS falta
                FROM estudiante e
                LEFT JOIN asistencia a
                  ON a.id_estudiante = e.id_estudiante
                 AND a.id_materia = e.id_materia
                 AND a.dia >= %s
                 AND a.dia < %s
                WHERE e.id_materia = %s AND e.activo = TRUE
                GROUP BY e.id_estudiante, e.nro_lista, e.ap_paterno, e.ap_materno, e.nombres
                ORDER BY e.nro_lista ASC
                """,
                (inicio, fin, id_materia),
            )
            return cur.fetchall()


@app.get("/asistencia/estudiante")
def asistencia_estudiante(
    nombre: str = Query(...),
    desde: Optional[str] = Query(None),
    hasta: Optional[str] = Query(None),
    id_materia: Optional[int] = Query(None),
):
    patron = f"%{to_upper(nombre)}%"
    sql = """
        SELECT
            a.dia,
            a.hora,
            COALESCE(a.estado, 'FALTA') AS estado,
            e.id_estudiante,
            e.nro_lista,
            e.ap_paterno,
            e.ap_materno,
            e.nombres,
            m.nombre_materia
        FROM estudiante e
        JOIN materia m ON m.id_materia = e.id_materia
        LEFT JOIN asistencia a ON a.id_estudiante = e.id_estudiante
        WHERE e.activo = TRUE
          AND UPPER(CONCAT_WS(' ', e.ap_paterno, e.ap_materno, e.nombres)) LIKE %s
    """
    params = [patron]

    if id_materia is not None:
        sql += " AND e.id_materia = %s"
        params.append(id_materia)
    if desde:
        sql += " AND a.dia >= %s"
        params.append(date.fromisoformat(desde))
    if hasta:
        sql += " AND a.dia <= %s"
        params.append(date.fromisoformat(hasta))

    sql += " ORDER BY a.dia ASC NULLS LAST, e.nro_lista ASC"

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            filas = cur.fetchall()

    for f in filas:
        if f["dia"] is not None:
            f["dia"] = str(f["dia"])
        if f["hora"] is not None:
            f["hora"] = str(f["hora"])[:8]
    return filas


@app.post("/asistencia/corregir")
def corregir_asistencia(data: dict):
    id_asistencia = data.get("id_asistencia")
    estado = to_upper(data.get("estado"))
    observacion = to_upper(data.get("observacion"))

    if estado not in ("ASISTIO", "PERMISO", "FALTA"):
        raise HTTPException(status_code=400, detail="ESTADO INVALIDO")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE asistencia
                SET estado = %s, observacion = %s
                WHERE id_asistencia = %s
                RETURNING id_asistencia, estado, observacion, cerrado
                """,
                (estado, observacion or None, int(id_asistencia)),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="REGISTRO NO ENCONTRADO")
        conn.commit()
    return row


@app.post("/asistencia/cerrar-dia")
def cerrar_dia(data: dict):
    id_materia = data.get("id_materia")
    dia_str = data.get("dia")
    dia_obj = date.fromisoformat(dia_str) if dia_str else date.today()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO asistencia (id_estudiante, id_materia, dia, hora, estado, observacion, cerrado)
                SELECT e.id_estudiante, e.id_materia, %s, NULL, 'FALTA', 'CIERRE AUTOMATICO', TRUE
                FROM estudiante e
                WHERE e.id_materia = %s AND e.activo = TRUE
                ON CONFLICT (id_estudiante, id_materia, dia)
                DO UPDATE SET cerrado = TRUE
                """,
                (dia_obj, int(id_materia)),
            )
        conn.commit()
    return {"materia": int(id_materia), "dia": str(dia_obj), "cerrado": True}


@app.get("/reportes/diario.pdf")
def reporte_diario_pdf(id_materia: int = Query(...), dia: Optional[str] = Query(None)):
    dia_obj = date.fromisoformat(dia) if dia else date.today()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.nro_lista, e.ap_paterno, e.ap_materno, e.nombres,
                       COALESCE(a.estado, 'FALTA') AS estado, a.hora
                FROM estudiante e
                LEFT JOIN asistencia a
                  ON a.id_estudiante = e.id_estudiante AND a.dia = %s
                WHERE e.id_materia = %s AND e.activo = TRUE
                ORDER BY e.nro_lista ASC
                """,
                (dia_obj, id_materia),
            )
            filas = cur.fetchall()

    buf = BytesIO()
    pdf = canvas.Canvas(buf, pagesize=letter)
    pdf.setTitle(f"ASISTENCIA_{dia_obj}")
    y = 750
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(40, y, f"REPORTE DIARIO DE ASISTENCIA - {dia_obj}")
    y -= 28
    pdf.setFont("Helvetica", 10)

    for f in filas:
        nombre = f"{f['nro_lista']:02d}. {f['ap_paterno']} {f['ap_materno'] or ''} {f['nombres']}".strip()
        detalle = f"{f['estado']} ({f['hora'] or '--:--:--'})"
        pdf.drawString(40, y, nombre)
        pdf.drawString(420, y, detalle)
        y -= 18
        if y < 60:
            pdf.showPage()
            y = 750
            pdf.setFont("Helvetica", 10)

    pdf.save()
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="asistencia_{dia_obj}.pdf"'},
    )
