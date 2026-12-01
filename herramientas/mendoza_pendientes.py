"""Genera datos/mendoza_pendientes.csv: padrón Polo TIC Mendoza menos lo ya fichado.
Insumo: datos/empresas_cuyo.csv + anotaciones de la revisión manual del 2026-12-01.
"""
import csv

COVERED = {
    "ARTORI TECH", "AUREOINNOVA S.A.S.", "BIGMEDIA ARGENTINA S.A.", "CASE S.A.",
    "CIRCLI SERVICIOS TECH S. A. S.", "ELECTROSOF S.A.", "GLOBALIS S.A.", "GPOWER S.A.",
    "GRUPO OESTE S.A.", "INTERBRAIN S.A.S.", "KAFE SISTEMAS S.R.L.", "LINKUP S.A.S.",
    "MATEWARE S.A.S.", "CONSULTORES MIDAS S.A.", "OMNITRONIC S.A.", "POSSUMUS S.R.L.",
    "SOLUS S.A.", "TIEMPOSOFT S.A.", "UNDERC0DE S.A.",
}

# empresa: (sitio, estado_sitio, evidencia, vertical, linkedin, prioridad, nota)
A = {
    "CEREBRO CURIOSO S.A.S.": (
        "cerebrocurioso.com.ar", "verificado",
        "Sitio 200: «robótica educativa, programación y tecnología… estamos en Mendoza»",
        "educacion", "", "1",
        "Talleres y contenidos para escuelas: es servicio educativo, no fábrica de software."),
    "ITC SOLUCIONES S.A.": (
        "itcsoluciones.com.ar", "verificado",
        "Sitio 200: software para salud y negocios, +25 años, producto Nuvalid",
        "software", "linkedin.com/company/itc-soluciones", "1",
        "El padrón lista dos filas para la misma empresa (también como «INFORMATICA Y TELECOMUNICACIONES S A»)."),
    "POWERSIS TECNOLOGIA S.A.S.": (
        "powersis.com.ar", "verificado",
        "Sitio 200: transformación IT y contact center · LinkedIn: San Rafael, fundada 1998, 51-200 empleados",
        "consultoria", "linkedin.com/company/powersis-tecnología", "1",
        "El socio más grande del padrón que sigue sin ficha. Figura en el Boletín Oficial de Mendoza."),
    "CORE DESARROLLOS S.A.S.": (
        "coredes.com.ar", "verificado (intermitente)",
        "HTML 200 en búsqueda («Software a medida, Consultoría IT y Productos Tecnológicos»); el sandbox no siempre conecta · reconocimiento en la categoría Tecnología (Los Andes) · sede Gobernador Videla 2299, Guaymallén (Boletín Oficial)",
        "software", "linkedin.com/company/core-desarrollos", "1",
        "Fundada 2025, 1-10 empleados según LinkedIn. Confirmar el sitio desde una red doméstica."),
    "CUENCO TECH S.A.": (
        "cuencotech.com", "verificado",
        "Sitio 200: IoT, conectividad, ciberseguridad y movilidad · Godoy Cruz · +54 9 261 758-3317",
        "iot", "linkedin.com/company/cuenco-tech-sa", "1",
        "Caso raro: perfil en LinkedIn sin descripción pero sitio con caso de negocio completo."),
    "ADMINISTRANET S.A.S.": (
        "administranet.com.ar", "verificado",
        "Sitio 200: «Software de gestión gratis más descargado de Argentina», consultores Odoo · Godoy Cruz, Mendoza",
        "saas", "linkedin.com/company/administranet-gestión", "1",
        "Producto propio con base instalada grande: SaaS, no software a medida."),
    "PXSOL S.A.S.": (
        "pxsol.com", "verificado",
        "Sitio 200: software para hoteles · Guaymallén y San Rafael, teléfono 261",
        "saas", "", "1",
        "Reservas hoteleras: producto con suscripción."),
    "QUIENVINO S.A.S.": (
        "quienvino.com", "verificado",
        "Sitio 200: «gestión de personas» · Mendoza · prensa local (Ciudadano, Los Andes) por la final nacional de un concurso de startups",
        "saas", "linkedin.com/company/quienvino", "1",
        "Control de asistencia con verificación de identidad: SaaS de RR. HH."),
    "ACONCAGUA SOFTWARE FACTORY S.A.": (
        "asf.ar (aconcaguasf.com)", "verificado",
        "200, redirige a asf.ar — «ASF · Software que resuelve», menciona Mendoza",
        "software", "", "1",
        "El dominio viejo asfsoftware.com está en venta (HugeDomains): no usar ese."),
    "HOLOS ARGENTINA S.A.": (
        "holos-consulting.com", "verificado",
        "Sitio 200: consultoría de negocio y producto · teléfono 261 654-1397 · Mendoza",
        "consultoria", "", "2",
        "Sin LinkedIn visible; la ficha se sostiene con el sitio."),
    "CODE FIRST SOLUTIONS S.A.S.": (
        "codefirstlab.com", "verificado (bloqueado al sandbox)",
        "Sitio con contenido (desarrollo a medida, IoT, staff augmentation) · perfil en Next from Argentina (Cancillería) · fundador en Luján de Cuyo (LinkedIn)",
        "software", "", "2",
        "El sandbox no llega al host; abrir desde el navegador para escribir la descripción."),
    "SCUBALIGHT STUDIOS S.A.S.": (
        "scubalightstudios.com", "verificado",
        "Sitio 200 con la marca · menciona Mendoza · ficha en gamescom latam 2025/2026",
        "software", "linkedin.com/company/scubalight-studios", "2",
        "Estudio de videojuegos: vertical software (no hay vertical de gaming)."),
    "EQUILYBRIO GROUP S.A.S.": (
        "equilybrio.ar", "verificado",
        "Sitio 200: «Consultoría + Ingeniería + AI» · Mendoza",
        "consultoria", "linkedin.com/company/equilybriogroup", "2",
        "Tiene tienda en TiendaNube aparte: no confundir con el negocio de servicios."),
    "SEQURE S.A.": (
        "sequre.com.ar", "verificado",
        "Sitio 200: soporte IT, infraestructura, telefonía IP, hosting y software factory · LinkedIn: Mendoza, fundada 2008",
        "infraestructura", "linkedin.com/company/sequre", "2",
        "Si el grueso es soporte, va a infraestructura; si pesa la software factory, revisar a software."),
    "ZONECTA S.A.S.": (
        "zonecta.com", "verificado",
        "Sitio 200: consultoría, integración de sistemas, automatización e IA",
        "consultoria", "linkedin.com/company/zonecta", "2",
        "Sin evidencia de radicación en el sitio; confirmar domicilio antes de publicar."),
    "CORPORA S.A.S.": (
        "somoscorpora.com", "verificado",
        "Sitio 200: soluciones IT con foco en IA · perfil en Next from Argentina (Cancillería) · LinkedIn, fundada 2021",
        "software", "linkedin.com/company/somoscorpora", "2",
        "Confirmar ciudad: ni el sitio ni LinkedIn la publican con claridad."),
    "ACACIA SECURITY S.A.S.": (
        "acaciasec.io", "verificado (Vercel bloquea el sandbox)",
        "Sitio con contenido sobre ciberseguridad (checkpoint de Vercel) · LinkedIn AcaciaSec declara sede en Pembroke Pines, Florida",
        "seguridad", "linkedin.com/company/acaciasecurity", "2",
        "Riesgo de homónimo o de empresa de EE. UU. con socio local: no publicar sin confirmar dotación en Mendoza."),
    "ELECTRONICA CEGA S.A.": (
        "", "solo LinkedIn",
        "LinkedIn «CEGA Electrónica S.A.» (computers and electronics manufacturing) y «CEGA Smart Cities»",
        "iot", "linkedin.com/company/cega-electronica", "2",
        "cega.com.ar es el Consejo Escolar de General Alvarado y cegagrupo.com es un fabricante metalúrgico: ninguno es la empresa."),
    "LILA SOLUTIONS S.A.S.": (
        "lila.com.ar (caído)", "caído",
        "lila.com.ar y lilastudio.com.ar no resuelven · LinkedIn «Lila Software Studio», Carrodilla (Luján de Cuyo), fundada 2020, 11-50 empleados",
        "software", "linkedin.com/company/lila-software", "2",
        "Dominio muerto pero empresa activa en LinkedIn y en prensa municipal (Desafío Catapulta 2023)."),
    "REDES DEL OESTE S.A.": (
        "gruporedesdeloeste.com.ar", "verificado",
        "Sitio 200 «Grupo Redes del Oeste» · ISP Westnet · PeeringDB",
        "infraestructura", "linkedin.com/company/grupo-redes-del-oeste", "3",
        "ISP: entra por la vertical infraestructura, igual que los demás proveedores de conectividad."),
    "NATION EMBARCA S.A.S.": (
        "embarca.tech", "verificado, identidad dudosa",
        "200 «Embarca Nation»: fondo/aceleradora («sumamos capital, metodología y red»); no menciona Mendoza",
        "", "", "3",
        "Puede no ser empresa de Mendoza ni ser tech de producto: verificar antes de invertir tiempo."),
    "RAONA ARGENTINA S.R.L.": (
        "raona.com", "verificado, sede a confirmar",
        "200: consultora con oficinas en Barcelona, Madrid y Buenos Aires; no publica Mendoza",
        "consultoria", "", "3",
        "Si no hay oficina ni dotación mendocina, aplica el criterio de Globant/Infocontrol: no se publica."),
    "BIOBOX S.A.": (
        "odoo.biobox.com.ar (caído)", "caído",
        "El subdominio Odoo no responde; bioboxcloud.com es un visor de estudios médicos sin datos de la empresa",
        "salud", "", "3",
        "Producto de gestión de estudios médicos; sin sitio propio vivo no hay con qué escribir la ficha."),
    "NOMADE SOFT S.R.L.": (
        "site.nomadesoft.com.ar", "placeholder",
        "WordPress recién instalado con la página «Sample Page»; nomadesoft.com.ar solo redirige ahí",
        "", "", "3",
        "Sin contenido no se puede clasificar. Contacto directo."),
    "ATHANOR S.A.S.": (
        "athanor-ai.com (a confirmar)", "sin confirmar",
        "Existe athanor-ai.com («proving or disproving computational claims»), pero nada lo ata a Mendoza",
        "", "", "3",
        "Nombre común: no dar por propio el dominio sin ver el CUIT o el domicilio en el sitio."),
    "ANDEN TECH S.A.S.": (
        "", "sin sitio",
        "Perfil «Andén» en Next from Argentina (Cancillería); anden.tech no resuelve",
        "", "", "3",
        "Confirmar si el perfil de Cancillería es esta S.A.S. antes de seguir."),
    "ARTIA S.A.": (
        "artia.com (a confirmar)", "sin confirmar",
        "artia.com aparece en directorios de marca; el padrón dice ARTIA S.A., sin web",
        "", "", "3",
        "Mendoza también tiene «ArtiaTec» (alianza con el Gobierno): puede ser la misma empresa con otro nombre."),
    "COL S.A.": (
        "", "solo LinkedIn",
        "El CSV trae linkedin.com/company/colsa-cs · LinkedIn «COL S.A.» IT services",
        "", "linkedin.com/company/colsa-cs", "3",
        "Sin sitio: contacto por LinkedIn."),
    "BERP S.A.S": (
        "berp.com (homónimo)", "homónimo",
        "berp.com es «Berp & Co», marca de EE. UU.",
        "", "", "3",
        "Búsqueda bloqueada por el homónimo; sin sitio propio detectado."),
    "RENT A SOFT S.A.": (
        "rentasoft.com (homónimo)", "homónimo",
        "rentasoft.com es software de alquiler de EE. UU.",
        "", "", "3",
        "Aparece en el catálogo de soluciones de Mendoza y en un reclamo ante la AAIP: existe, pero no publica web."),
    "INNOCAR S.A.S.": (
        "", "homónimos",
        "innocar.ca (Canadá) e innocar.es (España) no son la mendocina",
        "", "", "3",
        "Sin dominio propio identificable."),
    "CAR-SIM S.A.S.": (
        "", "homónimo",
        "carsim.com es Mechanical Simulation Corp. (EE. UU.)",
        "", "", "3",
        "El nombre sugiere simulación automotor; sin evidencia de sitio propio."),
    "VIRTUS CLOUD S.A.": (
        "", "homónimos",
        "virtuscloud.com.br y virtusdatacentres.com son de Brasil y Reino Unido",
        "", "", "3",
        "Sin dominio propio identificable."),
    "MAG S.R.L.": (
        "", "homónimo",
        "magautomation.com y maginternational.org no son la mendocina",
        "", "", "3",
        "Sin dominio propio identificable."),
    "EUROATLANTICA S.A.": (
        "", "homónimos",
        "Los resultados son de «Euroatlantica de Inversiones» (España)",
        "", "", "3",
        "Sin dominio propio identificable."),
    "ACONCAGUA SOFTWARE FACTORY S.A. (dup)": ("", "", "", "", "", "", ""),
    "SOLUTIONS HUB ARGENTINA S.A.S.": (
        "", "sin sitio",
        "Prensa (Los Andes): «AGP & ROD Solutions Hub Argentina: tecnología SAP desde Mendoza»",
        "consultoria", "", "2",
        "La nota de prensa es la única evidencia: buscar el sitio de AGP & ROD y confirmar la razón social."),
    "GRUPO VALUAR S.A.S.": (
        "grupovaluar.com", "verificado",
        "Sitio 200: soluciones certificadas en detección y mitigación de incendios · San Rafael",
        "fuera de rubro", "", "X",
        "Ingeniería contra incendios: no es empresa tech. Se excluye como el estudio jurídico."),
    "BLO BIENESTAR, LOGISTICA Y ORGANIZACION S.A.": (
        "", "sin sitio",
        "App «Wara seguimiento y control» y contratos del Gobierno de Mendoza (MendoTran)",
        "", "", "3",
        "Logística y control de flotas: puede entrar por software/iot, pero el negocio es la operación."),
    "STK INTRALOGISTICS S.A.S.": (
        "", "sin sitio",
        "Solo aparece en el Boletín Oficial de Mendoza y en perfiles de logística",
        "", "", "3",
        "Intralogística: probablemente fuera de rubro."),
    "ENCARGOS PRIMERA MILLA S.A.S.": (
        "", "sin sitio",
        "Sin web; el patrón sugiere logística de última milla",
        "", "", "3",
        "Verificar rubro antes de descartar."),
    "A.C.P. INGENIERIA EN SISTEMAS S.R.L.": (
        "", "sin sitio",
        "Publica la app SIDICO (bienes de uso) para el Estado; LinkedIn de un socio",
        "", "", "3",
        "Proveedor del Estado; sin sitio ni descripción pública."),
    "AUTHENWARE ARGENTINA S.A.": (
        "", "extinta",
        "AuthenWare Corporation (EE. UU.) aparece en prensa 2008; el nombre argentino figura en el catálogo provincial de 2020",
        "", "", "X",
        "Sin operación detectable hoy: no se publica. Dejar la fila como registro histórico."),
}

csv_out = "datos/mendoza_pendientes.csv"
# Altas ya publicadas en app/datos/empresas.json (2026-12-01).
CARGADAS = {
    "POWERSIS TECNOLOGIA S.A.S.", "ITC SOLUCIONES S.A.", "CORE DESARROLLOS S.A.S.",
    "CUENCO TECH S.A.", "CEREBRO CURIOSO S.A.S.", "QUIENVINO S.A.S.",
    "ADMINISTRANET S.A.S.", "PXSOL S.A.S.", "ACONCAGUA SOFTWARE FACTORY S.A.",
}

with open(csv_out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["empresa", "tipo_padron", "estado_directorio", "sitio", "estado_sitio",
                "evidencia_radicacion", "vertical_propuesta", "linkedin", "prioridad", "nota"])
    for r in csv.DictReader(open("datos/empresas_cuyo.csv", encoding="utf-8-sig")):
        if r["provincia"] != "Mendoza" or r["empresa"] in COVERED:
            continue
        name = r["empresa"]
        if r["tipo"] == "institución":
            w.writerow([name, "institución", "fuera de alcance", "", "", "", "", "", "X",
                        "No es empresa: universidad, municipio, fundación u obra social."])
            continue
        if r["tipo"] == "persona/sin forma":
            w.writerow([name, "persona/sin forma", "sin ficha", "", "", "", "", r.get("linkedin", ""), "3",
                        "Monotributista o marca personal: requiere decidir si el directorio lista personas."])
            continue
        a = A.get(name)
        if a:
            sitio, estado, evid, vert, li, prio, nota = a
            w.writerow([name, "empresa", "publicada" if name in CARGADAS else "sin ficha",
                        sitio, estado, evid, vert, li, prio, nota])
        else:
            w.writerow([name, "empresa", "sin ficha", "", "sin sitio detectado", "", "", r.get("linkedin", ""), "3",
                        "Sin web ni LinkedIn con evidencia: contacto directo."])
print("ok")
