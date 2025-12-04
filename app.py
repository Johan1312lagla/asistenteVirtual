from flask import Flask, request, jsonify, render_template
import os
import json
import random
import time
import re
from datetime import datetime

# ==========================================
# PROCESO 1: CONFIGURACIÓN INICIAL (P1)
# ==========================================
app = Flask(__name__)
DB_PATH = 'pacientes'

if not os.path.exists(DB_PATH):
    os.makedirs(DB_PATH)
    print(f"[P1] Base de datos inicializada en: {DB_PATH}/")

# ==========================================
# PROCESO 2: LLM BASE (P2) - FALLBACK
# ==========================================
def p2_llm_fallback(mensaje, paciente):
    cirugia_tipo = paciente.get('cirugia_tipo', 'general')
    nombre = paciente.get('nombres', 'Paciente')
    
    tips_rapidos = {
        'muneca': "mantener la mano elevada por encima del corazón y mover los dedos.",
        'tobillo': "NO apoyar el pie bajo ninguna circunstancia y elevar la pierna.",
        'clavicula': "usar el cabestrillo todo el tiempo y no levantar el brazo.",
        'hombro': "dormir semi-sentado y hacer los ejercicios pendulares suaves."
    }
    consejo = tips_rapidos.get(cirugia_tipo, "seguir las indicaciones de alta.")

    return f"""
    🤔 <b>No estoy 100% seguro de eso, {nombre}.</b><br><br>
    Mi base de datos se actualiza constantemente. Por seguridad, lo mejor es consultar esa duda específica con tu médico.<br>
    Mientras tanto, recuerda: <b>{consejo}</b>
    """

# ==========================================
# PROCESO 3: PREPROCESAMIENTO (P3)
# ==========================================
def p3_preprocesar_chat(data):
    mensaje = data.get('mensaje', '').lower()
    paciente = data.get('paciente', {})
    return mensaje, paciente

# ==========================================
# PROCESO 5: GESTIÓN DE PACIENTES (P5)
# ==========================================
def p5_registrar_paciente(data):
    datos = data.get('datos_paciente')
    medicamentos = data.get('medicamentos')
    cirugia_tipo = data.get('cirugia_tipo', 'general')
    
    if datos and medicamentos:
        numero = random.randint(0, 9999)
        codigo = f"HC{numero:04d}"
        
        paciente_full = {
            **datos,
            'cirugia_tipo': cirugia_tipo,
            'medicamentos': medicamentos,
            'codigo_acceso': codigo,
            'fecha_registro': datetime.now().isoformat(),
            'historial_sintomas': [],
            'historial_tomas': []
        }
        
        with open(f"{DB_PATH}/{codigo}.json", 'w', encoding='utf-8') as f:
            json.dump(paciente_full, f, indent=4, ensure_ascii=False)
            
        return jsonify({'status': 'ok', 'codigo_acceso': codigo, 'cirugia_tipo': cirugia_tipo})
    return jsonify({'status': 'error'})

def p5_validar_login(data):
    codigo = data.get('codigo')
    ruta = f"{DB_PATH}/{codigo}.json"
    
    if os.path.exists(ruta):
        with open(ruta, 'r', encoding='utf-8') as f:
            paciente_data = json.load(f)
        return jsonify({'status': 'ok', 'pacienteData': paciente_data})
    
    return jsonify({'status': 'error', 'mensaje': 'Código no encontrado'})

# ==========================================
# PROCESO 6: REGISTROS (SÍNTOMAS Y MEDICAMENTOS) (P6)
# ==========================================
def obtener_paciente_actualizado(codigo):
    ruta = f"{DB_PATH}/{codigo}.json"
    if os.path.exists(ruta):
        with open(ruta, 'r', encoding='utf-8') as f:
            return json.load(f), ruta
    return None, None

def p6_registrar_sintomas(data):
    paciente_in = data.get('paciente', {})
    codigo = paciente_in.get('codigo_acceso')
    paciente_full, ruta = obtener_paciente_actualizado(codigo)
    
    if not paciente_full: return jsonify({'status': 'error'})

    nuevo_registro = {
        'fecha': datetime.now().strftime("%Y-%m-%d %H:%M"),
        'dolor': int(data.get('dolor', 0)),
        'temperatura': float(data.get('temperatura', 0)),
        'sintomas_seleccionados': data.get('sintomas', []),
        'observaciones': data.get('observaciones', '')
    }
    
    if 'historial_sintomas' not in paciente_full: paciente_full['historial_sintomas'] = []
    paciente_full['historial_sintomas'].append(nuevo_registro)
    
    with open(ruta, 'w', encoding='utf-8') as f:
        json.dump(paciente_full, f, indent=4, ensure_ascii=False)
    
    dolor = nuevo_registro['dolor']
    temp = nuevo_registro['temperatura']
    msg_ia = "✅ Datos registrados correctamente."
    estado = "ok"

    if dolor >= 8:
        msg_ia = "⚠️ <b>ALERTA DE DOLOR:</b> Tu nivel es muy alto. Verifica si ya tomaste tu medicación."
        estado = "alerta"
    elif temp >= 38:
        msg_ia = "⚠️ <b>ALERTA DE FIEBRE:</b> Tienes temperatura alta. Contacta a tu médico."
        estado = "alerta"

    return jsonify({'status': estado, 'mensaje_ia': msg_ia})

def p6_registrar_medicamento(data):
    paciente_in = data.get('paciente', {})
    codigo = paciente_in.get('codigo_acceso')
    paciente_full, ruta = obtener_paciente_actualizado(codigo)

    nombre_med = data.get('med_nombre')
    
    if paciente_full:
        nueva_toma = {
            'fecha': datetime.now().strftime("%Y-%m-%d %H:%M"),
            'medicamento': nombre_med,
            'accion': 'TOMADO ✅'
        }
        if 'historial_tomas' not in paciente_full: paciente_full['historial_tomas'] = []
        paciente_full['historial_tomas'].append(nueva_toma)
        
        with open(ruta, 'w', encoding='utf-8') as f:
            json.dump(paciente_full, f, indent=4, ensure_ascii=False)

    return jsonify({
        'status': 'ok',
        'mensaje_humano': f"✅ Registrado: {nombre_med}.<br>Añadido al reporte."
    })

# ==========================================
# PROCESO 7: BASE DE CONOCIMIENTO RAG (P7) - AMPLIADO Y FORMATEADO
# ==========================================
def p7_obtener_base_conocimiento(cirugia_tipo):

    # 1. INTERACCIÓN SOCIAL (Saludos y Modales) - ¡ESTO FALTABA!
    interaccion_social = {
        'saludo': {
            'keywords': ['hola', 'buenos dias', 'buenas', 'que tal', 'hi', 'alo'],
            'respuesta': f"👋 **Hola.** Soy tu asistente de recuperación para **{cirugia_tipo.upper()}**.\n\nEstoy aquí para guiarte en:\n1. Cuidados de la herida.\n2. Manejo del dolor.\n3. Dudas sobre medicamentos y actividades."
        },
        'gracias': {
            'keywords': ['gracias', 'agradecido', 'ok', 'listo', 'perfecto', 'excelente'],
            'respuesta': "👍 **¡De nada!**\n\nRecuerda registrar tus síntomas hoy en la pestaña de 'Registrar Síntomas' para mantener tu historial al día. ¡Recupérate pronto!"
        }
    }
    
    # 1. INTERACCIÓN BÁSICA Y GENERAL (Aplica a todos)
    comun = {
        'saludo': {
            'keywords': ['hola', 'buenos dias', 'buenas', 'que tal', 'hi', 'alo'],
            'respuesta': f"👋 **Hola.** Soy tu asistente de recuperación para **{cirugia_tipo.upper()}**.\n\nEstoy aquí para guiarte en:\n1. Cuidados de la herida.\n2. Manejo del dolor.\n3. Dudas sobre medicamentos y actividades."
        },
        'gracias': {
            'keywords': ['gracias', 'agradecido', 'ok', 'listo', 'perfecto', 'excelente'],
            'respuesta': "👍 **¡De nada!**\n\nRecuerda registrar tus síntomas hoy en la pestaña de 'Registrar Síntomas' para mantener tu historial al día. ¡Recupérate pronto!"
        },
        'fiebre': {
            'keywords': ['fiebre', 'calentura', '38', '39', 'tiritona', 'escalofrio'],
            'respuesta': "🌡️ **PROTOCOLO DE FIEBRE:**\n1. Tómate la temperatura con termómetro.\n2. **Si es < 38°C:** Es febrícula normal post-cirugía. Hidrátate.\n3. **Si es > 38°C:** Es ALERTA de infección. Contacta a tu médico inmediatamente."
        },
        'alcohol': {
            'keywords': ['alcohol', 'cerveza', 'vino', 'tomar', 'beber', 'fiesta', 'licor'],
            'respuesta': "🍷 **ALCOHOL Y CIRUGÍA:**\n1. **Prohibido** mientras tomes antibióticos o analgésicos fuertes (tramadol, codeína).\n2. El alcohol aumenta el sangrado y la hinchazón.\n3. Retrasa la cicatrización de la herida.\n❌ Mejor espera a terminar la medicación."
        },
        'fumar': {
            'keywords': ['fumar', 'cigarro', 'tabaco', 'vape', 'fumo'],
            'respuesta': "🚭 **TABACO = PELIGRO:**\n1. La nicotina contrae los vasos sanguíneos.\n2. **Evita que el hueso pegue** (aumenta riesgo de no unión).\n3. Multiplica el riesgo de infección en la herida.\n⚠️ ¡Intenta no fumar estas semanas!"
        },
        'medicacion': {
            'keywords': ['pastilla', 'medicina', 'medicamento', 'dosis', 'horario', 'tomar'],
            'respuesta': "💊 **SOBRE TU MEDICACIÓN:**\n1. Ve a la pestaña **'Mis Medicamentos'** para ver tus horas exactas.\n2. Si el dolor es fuerte, no esperes a que sea insoportable.\n3. Si tienes dudas sobre efectos secundarios, consulta a tu farmacéutico."
        },
        'hielo': {
            'keywords': ['hielo', 'frio', 'calor', 'compresa', 'gel'],
            'respuesta': "❄️ **USO DE HIELO:**\n1. Aplica hielo 15-20 minutos cada 2-3 horas.\n2. **NUNCA** directo sobre la piel (usa un paño fino).\n3. No mojes el vendaje o yeso.\n4. El hielo es el mejor antiinflamatorio natural."
        },
        'urgencia_general': {
            'keywords': ['urgencia', 'emergencia', 'grave', 'morir', 'respirar', 'pecho'],
            'respuesta': "🚨 **SI ES UNA EMERGENCIA VITAL:**\n1. Dolor de pecho o falta de aire.\n2. Sangrado que no para con presión.\n3. Desmayos.\n📞 **Llama inmediatamente al 911 (o número de emergencia local) y ve al hospital.**"
        }
    }

    # 2. CEREBROS TOTALMENTE INDEPENDIENTES
    bases_datos = {
        # ---------------------------------------------------------
        # ✋ MUÑECA (Radio Distal / Cúbito)
        # ---------------------------------------------------------
        'muneca': {
            'info_clave': "🚫 No cargar peso. ⬆️ Mano siempre arriba. ✋ Mover dedos.",
            
            # --- INFO ORIGINAL (MANTENIDA) ---
            'dolor_especifico': {
                'keywords': ['dolor', 'duele', 'palpita', 'punzada', 'arde', 'molestia'],
                'respuesta': "💊 **DOLOR DE MUÑECA:** Es normal sentir que la mano 'late'. Esto pasa cuando la bajas. \n✅ **Solución:** Mantén la mano SIEMPRE por encima del nivel del corazón (apóyala en una almohada sobre tu pecho). Si el yeso te aprieta mucho, ve a urgencias."
            },
            'cuidado_herida': {
                'keywords': ['limpi', 'curar', 'herida', 'puntos', 'grapas', 'alcohol', 'agua oxigenada', 'yodo', 'lavar herida'],
                'respuesta': "🩹 **CUIDADO DE LA HERIDA:** \n1. Mantén la herida **limpia y seca**. \n2. Si el médico lo autorizó, lava suavemente con agua y jabón neutro (sin frotar, solo deja correr el agua). \n3. Seca con toquecitos usando una gasa estéril. \n❌ **NO uses alcohol, agua oxigenada ni yodo** directamente sobre la herida, ya que queman el tejido nuevo y retrasan la cicatrización."
            },
            'dedos': {
                'keywords': ['dedos', 'mover', 'hinchados', 'gordos', 'morados', 'movimiento'],
                'respuesta': "✋ **CUIDADO DE DEDOS:** Debes moverlos TODO el tiempo. \n1. Haz 'garras' y estira. \n2. Toca el pulgar con cada dedo. \n3. Si se ponen morados o fríos y no mejoran al elevar el brazo, es una urgencia."
            },
            'baño': {
                'keywords': ['bañ', 'ducha', 'aseo', 'agua', 'mojar', 'lavar'],
                'respuesta': "🚿 **BAÑO CON YESO/FÉRULA:** \n1. Envuelve el brazo en una bolsa de basura gruesa o film de cocina. \n2. Sella los bordes con cinta adhesiva. \n3. Dúchate con el brazo levantado fuera del agua. \n⚠️ Si se moja el yeso por dentro, debes ir a que te lo cambien (riesgo de hongos)."
            },
            'comida': {
                'keywords': ['comer', 'comida', 'dieta', 'alimento', 'nutricion'],
                'respuesta': "🦴 **DIETA PARA HUESOS:** Necesitas **Calcio y Vitamina D**. \n✅ Come: Queso, yogurt, leche, almendras, brócoli. \n❌ Evita: El exceso de **SAL** (embutidos, papas fritas) porque hace que los dedos se hinchen más dentro del yeso."
            },
            'dormir': {
                'keywords': ['dormir', 'noche', 'sueño', 'cama', 'posicion'],
                'respuesta': "😴 **DORMIR CON MUÑECA ROTA:** No duermas con el brazo colgando fuera de la cama. Pon una almohada al lado de tu cuerpo y apoya el brazo ahí, de modo que la mano quede más alta que el codo."
            },
            'conducir': {
                'keywords': ['conducir', 'manejar', 'auto', 'carro', 'moto'],
                'respuesta': "🚗 **CONDUCIR:** **Prohibido.** No tienes fuerza de agarre para el volante y ante una emergencia no podrás reaccionar. Además, el seguro no te cubre si llevas yeso. Espera a que el médico te de el alta (aprox 6 semanas)."
            },
            'alarma': {
                'keywords': ['pus', 'fiebre', 'olor', 'sangre', 'mancha', 'rojo'],
                'respuesta': "🚨 **ALERTA MUÑECA:** Ve a urgencias si: \n- Los dedos están blancos o azules y no los sientes. \n- El dolor es insoportable incluso con medicación. \n- Manchas el yeso con líquido/sangre desde adentro."
            },

            # --- INFO NUEVA AÑADIDA (Investigada y Formateada) ---
            'trabajo_oficina': {
                'keywords': ['trabaj', 'teclado', 'computadora', 'ordenador', 'escribir', 'mouse'],
                'respuesta': "💻 **TRABAJO DE OFICINA:**\n1. Puedes usar la mano sana libremente.\n2. **No teclees** con la mano operada hasta que el médico lo permita.\n3. Si usas ratón, hazlo con la otra mano.\n4. Haz pausas frecuentes para elevar el brazo por encima de la cabeza."
            },
            'deporte': {
                'keywords': ['deporte', 'gym', 'gimnasio', 'correr', 'ejercicio', 'pesas'],
                'respuesta': "🏋️ **ACTIVIDAD FÍSICA:**\n1. **Caminar:** Permitido y recomendado para la circulación.\n2. **Correr/Saltar:** Prohibido por el impacto que vibra en el hueso.\n3. **Pesas:** Absolutamente prohibido levantar peso con ese brazo hasta la consolidación total (aprox 8-12 semanas)."
            },
            'picazon': {
                'keywords': ['pica', 'rascar', 'picazon', 'comezon'],
                'respuesta': "🐜 **PICAZÓN DENTRO DEL YESO:**\n1. **Nunca** introduzcas objetos (agujas, reglas) para rascarte; podrías hacerte una herida que se infecte sin verla.\n2. Usa un secador de pelo en modo **AIRE FRÍO** apuntando dentro del yeso.\n3. Da golpecitos suaves sobre el yeso (no sobre la piel)."
            },
            # --- Los 10 módulos adicionales ya entregados ---
            'inflamacion': {
                'keywords': ['hinchado', 'inflamado', 'edema', 'hinchazon', 'se inflamó'],
                'respuesta': "🧊 **INFLAMACIÓN:**\n1. Mano elevada.\n2. Frío 15 min.\n3. Mover dedos."
            },
            'dormir_con_dolor': {
                'keywords': ['dormir con dolor', 'dolor noche', 'noche duele', 'no puedo dormir'],
                'respuesta': "🌙 **DOLOR NOCTURNO:**\n1. Mano arriba.\n2. Medicación antes de dormir.\n3. Evitar dormir del lado del yeso."
            },
            'trabajo_fisico': {
                'keywords': ['trabajo pesado', 'cargar', 'levantar', 'obra', 'campo'],
                'respuesta': "🛠️ **TRABAJO PESADO:**\n1. Nada de carga.\n2. Evitar vibración.\n3. Tareas sin esfuerzo."
            },
            'movilidad': {
                'keywords': ['rigido', 'movilidad', 'duro', 'no puedo mover'],
                'respuesta': "🤚 **RIGIDEZ NORMAL:**\n1. Inmovilización.\n2. Mover dedos.\n3. Mover codo/hombro."
            },
            'rehabilitacion': {
                'keywords': ['rehabilitacion', 'fisio', 'terapia'],
                'respuesta': "🧑‍⚕️ **FISIO:**\n1. Solo con autorización.\n2. Recupera fuerza.\n3. Progresivo."
            },
            'sensibilidad_rara': {
                'keywords': ['hormigueo', 'adormecido', 'cosquilleo', 'entumido', 'no siento'],
                'respuesta': "⚡ **HORMIGUEO:**\n1. Elevar.\n2. Mover dedos.\n3. Quitar anillos."
            },
            'golpe_yeso': {
                'keywords': ['golpe', 'choque', 'pegué', 'se cayó'],
                'respuesta': "💥 **GOLPE:**\n1. Revisar grietas.\n2. Si hay dolor fuerte → revisión.\n3. Elevar 20 min."
            },
            'olor_yeso': {
                'keywords': ['olor', 'huele', 'apestoso'],
                'respuesta': "👃 **OLOR:**\n1. Leve normal.\n2. Fuerte = infección.\n3. Revisar manchas."
            },
            'piel_escamosa': {
                'keywords': ['piel seca', 'descamada', 'blanca'],
                'respuesta': "🧴 **PIEL SECA:**\n1. Normal.\n2. Jabón suave.\n3. Hidratar."
            },
            'retorno_deporte_especifico': {
                'keywords': ['futbol', 'basket', 'tenis', 'padel', 'boxeo'],
                'respuesta': "🎯 **DEPORTE:**\n1. Sin contacto: 6–8 semanas.\n2. Contacto: 8–12.\n3. Alto impacto: +12."
            },
            # ======================================================
            # 🔹 5 CATEGORÍAS EXTRA
            # ======================================================

            'medicacion': {
                'keywords': ['medicacion', 'ibuprofeno', 'paracetamol', 'pastilla', 'medicina'],
                'respuesta': "💊 **MEDICACIÓN:**\n1. Toma solo lo indicado.\n2. No mezclar antiinflamatorios.\n3. No aumentar dosis."
            },
            'problemas_yeso': {
                'keywords': ['hundido', 'roto', 'se aflojó', 'cruje', 'flojo'],
                'respuesta': "🧱 **YESO PROBLEMAS:**\n1. Hundido → cambiar.\n2. Flojo → no sirve.\n3. Roto → revisión."
            },
            'consolidacion': {
                'keywords': ['consolidando', 'soldando', 'curando', 'ya pegó'],
                'respuesta': "🦴 **CONSOLIDACIÓN:**\n1. Menos dolor.\n2. Movimiento mejora.\n3. Radiografía confirma."
            },
            'que_no_hacer': {
                'keywords': ['no hacer', 'prohibido', 'evitar'],
                'respuesta': "❌ **EVITAR:**\n1. Cargar peso.\n2. Apoyar la mano.\n3. Mojar.\n4. Rascar dentro.\n5. Quitar el yeso."
            },
            'radiografias': {
                'keywords': ['radiografia', 'rayos x', 'placa', 'control'],
                'respuesta': "🩻 **RADIOGRAFÍAS:**\n1. Controlan desplazamiento.\n2. Se repiten 2–3 semanas.\n3. Indican si todo va bien."
            },

            # ======================================================
            # 🔥 15 NUEVAS CATEGORÍAS (AÑADIDAS AHORA)
            # ======================================================

            'mano_dormida_noche': {
                'keywords': ['mano dormida', 'se duerme', 'adormece noche', 'hormigueo noche'],
                'respuesta': "🌙 **MANO DORMIDA EN LA NOCHE:**\n1. Mantén el brazo elevado.\n2. Mueve los dedos 30 segundos.\n3. Evita dormir encima del yeso."
            },
            'revision_yeso_interior': {
                'keywords': ['presion yeso', 'roce yeso', 'punta yeso', 'molesta yeso'],
                'respuesta': "🔎 **MOLESTIA DENTRO DEL YESO:**\n1. No debe doler un punto específico.\n2. Si hay presión constante → ajustarlo.\n3. Si hay quemazón → urgencias."
            },
            'movimiento_codo_hombro': {
                'keywords': ['codo', 'hombro', 'mover brazo'],
                'respuesta': "💪 **MOVIMIENTO DEL BRAZO:**\n1. El codo y hombro DEBEN moverse.\n2. Evita inmovilizar todo el brazo.\n3. Reduce rigidez y dolor futuro."
            },
            'trabajos_especificos': {
                'keywords': ['peluquero', 'cocinero', 'pintor', 'musico', 'masajista'],
                'respuesta': "👷 **TRABAJOS ESPECÍFICOS:**\n1. Si requiere fuerza → esperar.\n2. Si es fino (músico) → esperar retiro del yeso.\n3. Siempre empezar suave."
            },
            'estetica_torcida': {
                'keywords': ['torcida', 'forma rara', 'deformada'],
                'respuesta': "🦴 **FORMA RARA TRAS YESO:**\n1. La hinchazón cambia forma.\n2. La atrofia muscular engaña.\n3. La radiografía define si está bien."
            },
            'cabestrillo': {
                'keywords': ['cabestrillo', 'sling'],
                'respuesta': "🩼 **CABESTRILLO:**\n1. Úsalo solo si te cansa.\n2. No lo uses todo el día.\n3. Mantén mano elevada."
            },
            'alcohol': {
                'keywords': ['alcohol', 'cerveza', 'vino'],
                'respuesta': "🍺 **ALCOHOL:**\n1. Evita si tomas antiinflamatorios.\n2. Retrasa la consolidación.\n3. Puede aumentar inflamación."
            },
            'videojuegos': {
                'keywords': ['videojuego', 'jugar', 'play', 'consola'],
                'respuesta': "🎮 **VIDEOJUEGOS:**\n1. Solo con mano sana.\n2. No apoyar la lesionada.\n3. Pausas para elevar brazo."
            },
            'ruidos_muneca': {
                'keywords': ['cruje', 'truena', 'sonido', 'ruido'],
                'respuesta': "🔊 **RUIDOS TRAS YESO:**\n1. Normal por rigidez.\n2. No debe doler.\n3. Si duele → fisio."
            },
            'recuperar_fuerza': {
                'keywords': ['fuerza', 'debil', 'sin fuerza'],
                'respuesta': "🦾 **FUERZA:**\n1. Se recupera 4–8 semanas.\n2. Ejercicios suaves.\n3. Fisio acelera recuperación."
            },
            'masajes': {
                'keywords': ['masaje', 'sobarse'],
                'respuesta': "💆 **MASAJES:**\n1. Suaves después del retiro.\n2. Nunca sobre el yeso.\n3. Útiles para inflamación."
            },
            'choques_electricos': {
                'keywords': ['choque', 'corriente', 'electrico'],
                'respuesta': "⚡ **CHOQUES ELÉCTRICOS:**\n1. Normales por nervios.\n2. Mejoran con movimiento.\n3. Si aumentan → revisión."
            },
            'suplementos': {
                'keywords': ['suplemento', 'vitamina', 'calcio'],
                'respuesta': "💊 **SUPLEMENTOS:**\n1. Vitamina D si lo receta médico.\n2. Calcio útil en déficit.\n3. No tomar por tu cuenta."
            },
            'vibracion_trabajo': {
                'keywords': ['vibracion', 'taladro', 'motosierra', 'martillo electrico'],
                'respuesta': "⚙️ **VIBRACIÓN:**\n1. Prohibido herramientas vibrantes.\n2. Empeoran consolidación.\n3. Esperar alta."
            },
            'fumar': {
                'keywords': ['fumar', 'cigarro', 'cigarrillo', 'tabaco'],
                'respuesta': "🚬 **FUMAR:**\n1. Retrasa consolidación.\n2. Duplica riesgo de no unión.\n3. Evitar completamente."
            },

            'retiro_yeso': {
                'keywords': ['quitar', 'retiro', 'cuando', 'semanas', 'tiempo'],
                'respuesta': "🗓️ **RETIRO DEL YESO:**\n1. Generalmente ocurre entre la semana 4 y 6, dependiendo de la radiografía.\n2. Al quitarlo, la muñeca estará rígida y la piel seca/descamada (es normal).\n3. No intentes quitártelo tú mismo en casa."
            }
        },

        # ---------------------------------------------------------
        # 🦶 TOBILLO (Peroné / Tibia distal)
        # ---------------------------------------------------------
        'tobillo': {
            'info_clave': "🚫 CARGA CERO (No pisar). ⬆️ Pierna en alto. ❄️ Hielo tras rodilla.",
            
            # --- INFO ORIGINAL (MANTENIDA) ---
            'dolor_especifico': {
                'keywords': ['dolor', 'duele', 'palpita', 'punzada', 'arde'],
                'respuesta': "💊 **DOLOR DE TOBILLO:** El dolor aparece porque la sangre baja a la pierna. \n✅ **La regla de oro:** Pie por encima de la nariz. Túmbate y pon 3 almohadas bajo la pierna. Hielo detrás de la rodilla ayuda mucho."
            },
            'cuidado_herida': {
                'keywords': ['limpi', 'curar', 'herida', 'puntos', 'grapas', 'lavar', 'bota', 'yeso', 'cicatriz'],
                'respuesta': "🩹 **HERIDA DE TOBILLO:** \n1. **Si tienes YESO:** ¡NO lo toques ni intentes limpiar dentro! Si pica o huele mal, ve al médico. \n2. **Si tienes BOTA WALKER:** Retírala sentado. Lava la herida con agua y jabón neutro sin frotar. \n⚠️ **IMPORTANTE:** Seca la piel al 100% antes de volver a ponerte la bota, la humedad ahí dentro crea hongos."
            },
            'apoyo': {
                'keywords': ['pisar', 'apoyar', 'caminar', 'andar', 'suelo', 'peso', 'pie'],
                'respuesta': "❌ **NO PISAR:** En cirugía de tobillo, la regla general es **CARGA CERO**. No apoyes el pie en el suelo ni para ir al baño (usa muletas). Si apoyas, puedes desplazar los tornillos y requerir otra cirugía."
            },
            'baño': {
                'keywords': ['bañ', 'ducha', 'aseo', 'agua', 'mojar'],
                'respuesta': "🚿 **BAÑO SENTADO:** \n1. Mete una silla de plástico estable en la ducha. \n2. Entra con muletas y siéntate. \n3. Pon la pierna operada sobre un banquito fuera del agua o envuélvela MUY bien en plástico. ¡No te resbales!"
            },
            'comida': {
                'keywords': ['comer', 'comida', 'dieta', 'alimento', 'peso', 'engordar'],
                'respuesta': "🥗 **DIETA DE INMOVILIDAD:** Como no vas a caminar por semanas, es fácil subir de peso (malo para el tobillo). \n✅ Come: Mucha fibra (ciruelas, avena) para evitar estreñimiento y muchas proteínas. \n❌ Reduce: Harinas, dulces y grasas."
            },
            'dormir': {
                'keywords': ['dormir', 'noche', 'sueño', 'cama', 'posicion'],
                'respuesta': "😴 **DORMIR CON TOBILLO:** Boca arriba. Eleva toda la pierna con almohadas formando una rampa. **Truco:** Deja el talón 'flotando' en el aire (que no toque el colchón) para evitar llagas por presión."
            },
            'trombosis': {
                'keywords': ['gemelo', 'pantorrilla', 'calambre', 'bola', 'caliente'],
                'respuesta': "🚨 **RIESGO DE TROMBO:** Al no mover la pierna, la sangre se estanca. Si sientes un dolor intenso en el gemelo (pantorrilla), calor o enrojecimiento en esa zona, ve a urgencias. Podría ser un coágulo."
            },

            'conducir': {
                'keywords': ['conducir', 'manejar', 'auto', 'carro'],
                'respuesta': "🚗 **CONDUCIR:** Absolutamente NO si es el pie derecho (freno/acelerador). Si es el izquierdo y tienes automático, consulta a tu médico, pero generalmente se prohíbe por el efecto de los analgésicos."
            },

            # --- INFO NUEVA AÑADIDA (Investigada y Formateada) ---
            'muletas': {
                'keywords': ['muletas', 'andador', 'bastones', 'brazos'],
                'respuesta': "🩼 **USO DE MULETAS:**\n1. Ajusta la altura: el mango debe estar a la altura de tu muñeca con el brazo relajado.\n2. **Secuencia:** Avanza las muletas, luego salta con la pierna sana.\n3. **Nunca** apoyes la axila sobre la muleta (daña los nervios), el peso va en las manos."
            },
            'color_pie': {
                'keywords': ['color', 'morado', 'negro', 'rojo', 'azul'],
                'respuesta': "🎨 **CAMBIOS DE COLOR:**\n1. Es **normal** que el pie se ponga morado/rojo oscuro cuando lo bajas al suelo (por gravedad).\n2. Debe recuperar su color normal al elevarlo nuevamente.\n3. Si está pálido/blanco y frío, es una urgencia."
            },
             # --- 30+ NUEVAS CATEGORÍAS AÑADIDAS ---
            'hinchazon': {
                'keywords': ['hinch', 'inflam', 'edema', 'gordo', 'grande'],
                'respuesta': "💧 **HINCHAZÓN POSTOPERATORIA:**\n✅ **Normal:** La hinchazón puede durar 3-6 meses. Es peor los primeros días.\n**Cómo reducirla:**\n- Pierna elevada 15-30° por encima del corazón 3-5 veces al día\n- Hielo 20 minutos cada hora (las primeras 48h)\n- Mueve los dedos constantemente\n⚠️ Si la hinchazón aumenta repentinamente o está muy caliente, consulta al médico."
            },
            
            'infeccion': {
                'keywords': ['infec', 'pus', 'supura', 'fiebre', 'caliente', 'rojo'],
                'respuesta': "🚨 **SIGNOS DE INFECCIÓN:**\n⚠️ Ve a urgencias si tienes:\n- Enrojecimiento que se extiende\n- Herida con pus o mal olor\n- Fiebre mayor a 38°C\n- Dolor que aumenta en lugar de mejorar\n- Zona muy caliente al tacto\n**La infección puede aparecer 1-2 semanas después de la cirugía.**"
            },
            
            'estrenimiento': {
                'keywords': ['estreñ', 'defecar', 'evacuar', 'baño', 'dias sin'],
                'respuesta': "💩 **ESTREÑIMIENTO POST-CIRUGÍA:**\n**Causas:** Analgésicos opioides + inactividad + deshidratación.\n✅ **Soluciones:**\n- Bebe 2-3 litros de agua al día\n- Come ciruelas pasas y fibra (avena, verduras)\n- Si puedes, camina 10-15 min al día\n- Laxantes suaves si no evacúas en 3-4 días (consulta antes)\n⚠️ NO hagas fuerza excesiva (puede afectar la cirugía)"
            },
            
            'medicamentos': {
                'keywords': ['medicamento', 'pastilla', 'analgesico', 'ibuprofeno', 'paracetamol'],
                'respuesta': "💊 **MEDICAMENTOS POSTOPERATORIOS:**\n**Analgésicos comunes:**\n- Paracetamol (cada 6-8h)\n- Ibuprofeno o diclofenac (cada 8h con comida)\n- Tramadol u opioides si dolor fuerte\n⚠️ **Efectos secundarios:**\n- Náuseas, mareos (opioides)\n- Estreñimiento (opioides)\n- Molestias gástricas (antiinflamatorios)\n✅ Toma con comida. NO combines sin consultar."
            },
            
            'rehabilitacion': {
                'keywords': ['fisio', 'ejercicio', 'rehabilit', 'recuper', 'terapia'],
                'respuesta': "🏋️ **REHABILITACIÓN DEL TOBILLO:**\n**Fase 1 (0-3 semanas):** Solo movimientos de dedos y hielo\n**Fase 2 (3-6 semanas):** Ejercicios de movilidad sin carga\n**Fase 3 (6-12 semanas):** Fortalecimiento progresivo\n**Fase 4 (3-6 meses):** Propiocepción y retorno al deporte\n⚠️ **NUNCA hagas ejercicios sin autorización del médico.**"
            },
            
            'ejercicios_movilidad': {
                'keywords': ['ejercicio tobillo', 'mover', 'flexion', 'extension'],
                'respuesta': "🔄 **EJERCICIOS DE MOVILIDAD:**\n(Solo cuando el médico lo autorice)\n1. **Flexión plantar:** Apunta dedos hacia abajo. Mantén 5 seg. x10\n2. **Flexión dorsal:** Dedos hacia ti. Mantén 5 seg. x10\n3. **Círculos:** Rota el tobillo lentamente 10 veces cada lado\n4. **Alfabeto:** Escribe letras en el aire con el pie\n✅ 3 series al día. Para si duele."
            },
            
            'propiocepcion': {
                'keywords': ['equilibrio', 'propiocep', 'estabilidad', 'balanceo'],
                'respuesta': "⚖️ **EJERCICIOS DE EQUILIBRIO:**\n(Solo fase avanzada - después de 8-12 semanas)\n1. **Apoyo monopodal:** Párate en un pie 30 segundos\n2. **Ojos cerrados:** Mismo ejercicio con ojos cerrados\n3. **Superficie inestable:** Usa almohada o bosu\n4. **Lanzar pelota:** Mantén equilibrio mientras lanzas una pelota\n⚠️ Ten algo cerca para agarrarte."
            },
            
            'fases_recuperacion': {
                'keywords': ['cuanto tiempo', 'cuando puedo', 'fases', 'etapas'],
                'respuesta': "📅 **FASES DE RECUPERACIÓN:**\n**Semanas 0-2:** Reposo total + hielo + elevación\n**Semanas 2-6:** Retiro de puntos, inicio de movilidad\n**Semanas 6-12:** Carga parcial progresiva con fisioterapia\n**Meses 3-6:** Fortalecimiento y retorno gradual a actividades\n**Meses 6-12:** Consolidación completa\n⚠️ Cada persona es diferente. Sigue las indicaciones de TU médico."
            },
            
            'cuando_pisar': {
                'keywords': ['cuando pisar', 'cuanto tiempo sin', 'cuando apoyo'],
                'respuesta': "👣 **CUÁNDO PUEDES PISAR:**\n**Depende del tipo de cirugía:**\n- Fracturas simples: 6-8 semanas\n- Fracturas complejas: 10-12 semanas\n- Reconstrucción ligamentosa: 8-10 semanas\n**Señales de que puedes empezar:**\n- Radiografía muestra consolidación\n- Médico te lo autoriza\n- Ausencia de dolor al intentar apoyo mínimo\n⚠️ **NO decidas por ti mismo. Espera la autorización médica.**"
            },
            
            'citas_medicas': {
                'keywords': ['cita', 'control', 'revision', 'seguimiento'],
                'respuesta': "📋 **CITAS DE SEGUIMIENTO:**\n**Calendario típico:**\n- Semana 1-2: Primera revisión + retiro de vendajes\n- Semana 2-3: Retiro de puntos/grapas\n- Semana 6: Radiografía de control\n- Semana 12: Evaluación de consolidación\n- Mes 6: Valoración final\n⚠️ **NO faltes a ninguna cita. Son cruciales para detectar problemas.**"
            },
            
            'radiografias': {
                'keywords': ['radiografia', 'placa', 'rayos x', 'imagen'],
                'respuesta': "📸 **RADIOGRAFÍAS DE CONTROL:**\n✅ **Cuándo se hacen:**\n- Inmediatamente post-cirugía\n- Semana 6 (verificar consolidación inicial)\n- Semana 12 (confirmar curación ósea)\n- Si hay dolor o sospecha de problema\n**Qué muestran:** Posición de placas/tornillos, callo óseo, consolidación.\n⚠️ El médico decide cuándo hay suficiente consolidación para cargar peso."
            },
            
            'placas_tornillos': {
                'keywords': ['placa', 'tornillo', 'metal', 'hardware', 'quitar'],
                'respuesta': "🔩 **PLACAS Y TORNILLOS:**\n**¿Se quedan para siempre?**\nGeneralmente SÍ, son de titanio y no causan problemas.\n**¿Cuándo se retiran?**\n- Si causan molestias (poco común)\n- Si hay irritación de tejidos\n- Mínimo 1-2 años después\n**¿Suenan en detectores?** Raramente. Lleva tu informe médico al viajar.\n✅ NO te preocupes, son biocompatibles."
            },
            
            'medias_compresion': {
                'keywords': ['media', 'compres', 'calcet', 'venosa'],
                'respuesta': "🧦 **MEDIAS DE COMPRESIÓN:**\n✅ **Beneficios:**\n- Previenen trombosis venosa\n- Reducen hinchazón\n- Mejoran circulación\n**Cómo usarlas:**\n- Póntelas al despertar (pierna menos hinchada)\n- Quítalas para dormir\n- Úsalas mínimo 6 semanas\n**Tipo recomendado:** Compresión media (18-21 mmHg)\n⚠️ Si te cuesta ponértelas, pide ayuda."
            },
            
            'temperatura_pie': {
                'keywords': ['frio pie', 'caliente', 'temperatura'],
                'respuesta': "🌡️ **TEMPERATURA DEL PIE:**\n⚠️ **PIE FRÍO:**\n- Puede ser normal por inmovilidad\n- Si también está pálido o azul: URGENCIA (problema circulatorio)\n⚠️ **PIE CALIENTE:**\n- Normal primeras semanas (inflamación)\n- Si aumenta + enrojecimiento + dolor: posible infección\n✅ **Compara con el otro pie para referencia.**"
            },
            
            'sensaciones_raras': {
                'keywords': ['hormigueo', 'entumec', 'adormec', 'cosquilleo', 'parestesia'],
                'respuesta': "⚡ **HORMIGUEO/ENTUMECIMIENTO:**\n✅ **Normal si:**\n- Es leve y mejora con los días\n- Aparece al bajar la pierna (mala circulación temporal)\n⚠️ **Consulta si:**\n- Empeora en lugar de mejorar\n- Impide mover dedos\n- Dura más de 2-3 semanas\n**Puede indicar:** Compresión nerviosa o vendaje muy apretado."
            },
            
            'tabaco_alcohol': {
                'keywords': ['fumar', 'cigarro', 'tabaco', 'alcohol', 'cerveza'],
                'respuesta': "🚭🍺 **TABACO Y ALCOHOL:**\n❌ **TABACO:**\n- Retrasa consolidación ósea 2-3 veces\n- Aumenta riesgo de infección\n- Empeora cicatrización\n- Abstente MÍNIMO 6-8 semanas\n❌ **ALCOHOL:**\n- Interactúa con analgésicos\n- Deshidrata (empeora hinchazón)\n- Evítalo primeras 2-3 semanas\n**Tu recuperación depende de ti.**"
            },
            
            'diabetes': {
                'keywords': ['diabetes', 'diabetico', 'azucar', 'glucosa'],
                'respuesta': "🩸 **PACIENTES DIABÉTICOS:**\n⚠️ **Mayor riesgo de:**\n- Infección (x3 más probable)\n- Retraso en cicatrización\n- Complicaciones vasculares\n✅ **Cuidados extra:**\n- Mantén glucosa controlada (<180 mg/dl)\n- Revisa el pie diariamente\n- Hidrata la piel (no entre dedos)\n- Consulta INMEDIATAMENTE cualquier cambio\n**Trabaja en equipo con tu endocrinólogo.**"
            },
            
            'picazon': {
                'keywords': ['pica', 'rasca', 'comezón', 'rascarse'],
                'respuesta': "🦟 **PICAZÓN EN EL YESO/BOTA:**\n✅ **Qué hacer:**\n- Usa secador de pelo en frío dentro del yeso\n- Golpea suavemente el yeso (no rascas)\n- Antihistamínico si es muy molesto\n❌ **NO HAGAS:**\n- Meter objetos para rascar (puede infectar)\n- Mojar el yeso\n- Echar polvos dentro\n⚠️ Si pica mucho + mal olor: puede ser infección."
            },
            
            'zapatos': {
                'keywords': ['zapato', 'calzado', 'zapatilla', 'tenis'],
                'respuesta': "👟 **CALZADO POSTOPERATORIO:**\n**Primeras semanas:** Bota walker o yeso\n**Después de autorización:**\n- Zapato deportivo ancho y cómodo\n- Evita tacones mínimo 6 meses\n- Plantilla con soporte si el médico lo indica\n**NO uses:**\n- Sandalias (inestables)\n- Zapatos apretados\n- Tacones altos\n✅ El tobillo necesita estabilidad durante la consolidación."
            },
            
            'clima': {
                'keywords': ['clima', 'frio', 'calor', 'lluvia', 'humedad'],
                'respuesta': "🌦️ **CLIMA Y RECUPERACIÓN:**\n❄️ **FRÍO:**\n- Aumenta rigidez articular\n- Protege el pie con calcetines gruesos\n- Calienta antes de ejercicios\n☀️ **CALOR:**\n- Puede aumentar hinchazón\n- Hidrátate más\n- Eleva la pierna con frecuencia\n🌧️ **LLUVIA/HUMEDAD:**\n- Protege el yeso/bota del agua\n- Cuidado con superficies resbaladizas"
            },
            
            'trabajo': {
                'keywords': ['trabajo', 'laboral', 'oficina', 'empleo'],
                'respuesta': "💼 **RETORNO AL TRABAJO:**\n**Trabajo de oficina (sentado):** 2-4 semanas con pierna elevada\n**Trabajo de pie:** 8-12 semanas (depende consolidación)\n**Trabajo pesado:** 4-6 meses\n✅ **Adaptaciones:**\n- Solicita silla alta para elevar pierna\n- Pide breaks frecuentes\n- Trabaja desde casa si es posible\n⚠️ Necesitas baja médica certificada."
            },
            
            'deporte': {
                'keywords': ['deporte', 'gimnasio', 'correr', 'futbol', 'basket'],
                'respuesta': "⚽ **RETORNO AL DEPORTE:**\n**Natación/bici:** 3-4 meses (bajo impacto)\n**Correr:** 4-6 meses\n**Deportes de contacto:** 6-9 meses\n**Alto rendimiento:** 9-12 meses\n✅ **Requisitos previos:**\n- Autorización médica\n- Rango completo de movimiento\n- Fuerza muscular recuperada\n- Ejercicios de propiocepción dominados\n⚠️ Volver muy pronto = riesgo de nueva lesión."
            },
            
            'relaciones_sexuales': {
                'keywords': ['sexo', 'sexual', 'pareja', 'intim'],
                'respuesta': "❤️ **ACTIVIDAD SEXUAL:**\n✅ **Puedes retomarla cuando:**\n- No tengas dolor fuerte\n- Después de 2-3 semanas generalmente\n**Recomendaciones:**\n- Posiciones que no requieran apoyar el pie operado\n- Mantén la pierna elevada con almohadas\n- Comunica a tu pareja si algo duele\n- Ve despacio\n⚠️ Evita posiciones que fuercen el tobillo."
            },
            
            'peso_ideal': {
                'keywords': ['adelgazar', 'bajar peso', 'obesidad', 'sobrepeso'],
                'respuesta': "⚖️ **PESO Y RECUPERACIÓN:**\n✅ **Por qué es importante:**\n- Cada kilo extra = 3-4 kg de presión en el tobillo\n- Sobrepeso retrasa consolidación\n- Dificulta rehabilitación\n**Durante recuperación:**\n- Controla porciones (menos actividad = menos calorías)\n- Proteínas para cicatrización\n- Fibra para evitar estreñimiento\n**Meta:** Perder peso antes de cargar el tobillo."
            },
            
            'suplementos': {
                'keywords': ['suplemento', 'vitamina', 'calcio', 'colageno'],
                'respuesta': "💊 **SUPLEMENTOS ÚTILES:**\n✅ **Recomendados:**\n- **Calcio + Vitamina D:** 1000-1200mg/día (consolidación ósea)\n- **Vitamina C:** 500mg/día (cicatrización)\n- **Proteína:** Si no comes suficiente\n- **Omega 3:** Antiinflamatorio natural\n⚠️ **Evita:**\n- Dosis altas sin supervisión\n- Suplementos que interactúen con medicamentos\n**Consulta a tu médico antes de tomar cualquier suplemento.**"
            },
            
            'dolor_cronico': {
                'keywords': ['dolor cronico', 'dolor permanente', 'siempre duele'],
                'respuesta': "⚠️ **DOLOR CRÓNICO:**\n**Si el dolor persiste más de 6 meses:**\n- Puede ser síndrome de dolor regional complejo\n- Artritis postraumática\n- Consolidación defectuosa\n✅ **Opciones de tratamiento:**\n- Fisioterapia especializada\n- Medicamentos específicos\n- Bloqueos nerviosos\n- En casos extremos: cirugía revisional\n**NO normalices el dolor crónico. Busca ayuda especializada.**"
            },
            
            'rigidez': {
                'keywords': ['rigido', 'rigidez', 'no dobla', 'duro'],
                'respuesta': "🔒 **RIGIDEZ ARTICULAR:**\n✅ **Normal si:**\n- Es mayor por las mañanas\n- Mejora con movimiento suave\n- Disminuye gradualmente semana a semana\n**Cómo mejorarla:**\n- Baños tibios antes de ejercicios\n- Estiramientos suaves 3x/día\n- Fisioterapia regular\n- Masajes de movilización\n⚠️ **Consulta si:** No mejora después de 3-4 meses."
            },
            
            'caminar_normal': {
                'keywords': ['caminar normal', 'cojera', 'cojeo', 'renquear'],
                'respuesta': "🚶 **CUÁNDO CAMINARÁS NORMAL:**\n**Cojera leve:** 3-6 meses\n**Marcha completamente normal:** 6-12 meses\n**Factores que influyen:**\n- Gravedad de fractura\n- Edad del paciente\n- Cumplimiento con rehabilitación\n✅ **Para acelerar:**\n- Fisioterapia constante\n- Ejercicios de propiocepción\n- Fortalecimiento muscular completo\n⚠️ **La cojera prolongada puede causar problemas en rodilla/cadera.**"
            },
            
            'frio_calor': {
                'keywords': ['hielo calor', 'contraste', 'compresas'],
                'respuesta': "❄️🔥 **TERAPIA DE FRÍO Y CALOR:**\n❄️ **HIELO (primeros 7-10 días):**\n- 20 minutos cada 2 horas\n- Reduce inflamación y dolor\n- Envuelve en toalla (no directo)\n🔥 **CALOR (después de 2 semanas):**\n- Mejora circulación y flexibilidad\n- 15-20 minutos antes de ejercicios\n- Baños tibios (no calientes)\n🔄 **CONTRASTES (fase intermedia):**\n- Alterna frío/calor 10min cada uno\n⚠️ NUNCA calor en fase aguda."
            },
            
            'dudas_urgentes': {
                'keywords': ['urgencia', 'emergencia', 'cuando ir hospital'],
                'respuesta': "🚨 **CUÁNDO IR A URGENCIAS:**\n**VE INMEDIATAMENTE si tienes:**\n- Dolor súbito e intenso que empeora\n- Pie pálido, azul o muy frío\n- Fiebre mayor a 38.5°C\n- Pérdida de sensibilidad o movilidad de dedos\n- Pus/sangrado abundante en herida\n- Hinchazón excesiva repentina\n- Dolor intenso en pantorrilla (posible trombo)\n**NO esperes. Mejor prevenir complicaciones graves.**"
            },
            
            'ansiedad_depresion': {
                'keywords': ['ansie', 'depre', 'triste', 'estres', 'mental'],
                'respuesta': "🧠 **SALUD MENTAL:**\n✅ **Es NORMAL sentir:**\n- Frustración por inmovilidad\n- Ansiedad por recuperación\n- Tristeza o aburrimiento\n**Qué hacer:**\n- Habla con familia/amigos\n- Establece metas pequeñas diarias\n- Mantén rutinas\n- Practica técnicas de relajación\n- Considera apoyo psicológico profesional\n⚠️ La salud mental afecta la recuperación física. No la descuides."
            },
            
            'ninos': {
                'keywords': ['niño', 'niña', 'hijo', 'bebe', 'cargar'],
                'respuesta': "👶 **CARGAR NIÑOS:**\n❌ **Primeras 6-8 semanas:** NO cargues niños\n⚠️ **Después:**\n- Solo niños pequeños (menos de 10kg)\n- Sentada/o con apoyo\n- Evita caminar cargándolos\n**Alternativas:**\n- Pide ayuda a familia\n- Juega sentada/o en el suelo\n- Crea espacios seguros para el niño\n**El peso extra puede desplazar la fractura.**"
            },
            
            'mascotas': {
                'keywords': ['perro', 'gato', 'mascota', 'animal'],
                'respuesta': "🐕 **CUIDADO CON MASCOTAS:**\n⚠️ **Riesgos:**\n- Perros grandes pueden tirar/empujar\n- Pueden pisar el pie operado\n- Saltos inesperados\n✅ **Precauciones:**\n- Mantén mascotas tranquilas las primeras semanas\n- Usa puerta para separarlos si es necesario\n- Pide ayuda para pasear al perro\n- Cuida que no se acuesten sobre tu pie\n**Tu mascota no entiende tu lesión. Sé cuidadoso.**"
            },
            'viajar': {
                'keywords': ['viajar', 'avion', 'vuelo', 'viaje'],
                'respuesta': "✈️ **VIAJES:**\n1. Evita vuelos largos las primeras 6 semanas (riesgo de trombosis).\n2. Si debes viajar, mueve los dedos del pie constantemente.\n3. Mantén la pierna elevada en el pasillo si es posible."
            }
        },

        # ---------------------------------------------------------
        # 🦴 CLAVÍCULA
        # ---------------------------------------------------------
        'clavicula': {
            'info_clave': "🧣 Cabestrillo obligatorio. 🚫 No levantar brazo >90°. 😴 Dormir semi-sentado.",
            
            # --- INFO ORIGINAL (MANTENIDA) ---
            'dolor_especifico': {
                'keywords': ['dolor', 'duele', 'hombro', 'cuello', 'espalda'],
                'respuesta': "💊 **DOLOR CLAVÍCULA:** Es normal que duela también el cuello y la espalda por la mala postura. Usa el cabestrillo para descansar el peso del brazo. Aplica hielo en la zona frontal (sin mojar la herida)."
            },

            'cuidado_herida': {
                'keywords': ['limpi', 'curar', 'herida', 'puntos', 'grapas', 'lavar', 'apósito', 'parche'],
                'respuesta': "🩹 **HERIDA EN CLAVÍCULA:** \n1. Esta zona suda mucho. Limpia suavemente con agua y jabón y seca con toquecitos. \n2. Deja la herida al aire un rato antes de vestirte. \n3. Evita que la correa del cabestrillo o la ropa rocen directo sobre los puntos (puedes poner una gasita seca de protección)."
            },

            'brazo': {
                'keywords': ['mover', 'brazo', 'levantar', 'coger', 'mano'],
                'respuesta': "🔒 **MOVILIDAD:** \n✅ SÍ: Mover la muñeca y abrir/cerrar la mano. \n❌ NO: Levantar el brazo por encima del hombro (90°). No cargues mochilas ni bolsos en ese lado por 3 meses."
            },

            'baño': {
                'keywords': ['bañ', 'ducha', 'aseo', 'axila', 'sobaquo'],
                'respuesta': "🚿 **BAÑO DIFÍCIL:** \n1. Quítate el cabestrillo con cuidado. \n2. Deja el brazo colgar muerto al lado del cuerpo. \n3. Para lavar la axila: inclina tu cuerpo hacia el lado sano, la gravedad separará el brazo un poco. Pasa la esponja suavemente."
            },

            'dormir': {
                'keywords': ['dormir', 'noche', 'sueño', 'cama', 'sentado'],
                'respuesta': "😴 **DORMIR SEMI-SENTADO:** Es la cirugía que más duele al dormir. NO te tumbes plano. Usa un sillón reclinable o muchas almohadas para dormir a 45 grados. Pon un cojín pequeño detrás del codo para que el hombro no se vaya hacia atrás."
            },

            'ropa': {
                'keywords': ['ropa', 'vestir', 'camisa', 'camiseta', 'sosten', 'brasier'],
                'respuesta': "👕 **VESTIMENTA:** \n- Usa camisas de botones al frente. \n- **Al poner:** Mete primero el brazo malo. \n- **Al quitar:** Saca último el brazo malo. \n- Mujeres: Evita sostenes que aprieten justo en el hueso; usa tops deportivos suaves."
            },

            'comida': {
                'keywords': ['comer', 'comida', 'dieta'],
                'respuesta': "🍗 **DIETA:** Enfócate en **Proteínas** (Huevo, carne, legumbres) para reparar el músculo y hueso. Vitamina C (naranja, kiwi) ayuda a cicatrizar la piel."
            },

            # --- INFO NUEVA AÑADIDA (Investigada y Formateada) ---
            'postura': {
                'keywords': ['postura', 'joroba', 'recto', 'encorvado'],
                'respuesta': "🧘 **POSTURA:**\n1. Es común querer encorvarse hacia adelante para proteger el brazo.\n2. Intenta llevar los hombros suavemente hacia atrás cuando estés sentado.\n3. No dejes que el hombro 'caiga' hacia adelante todo el día para evitar dolor de espalda."
            },
            'bulto': {
                'keywords': ['bulto', 'bola', 'hueso', 'salido', 'deformidad'],
                'respuesta': "🦴 **BULTO EN LA CLAVÍCULA:**\n1. Es normal sentir un abultamiento duro donde fue la fractura.\n2. Es el 'callo óseo' (hueso nuevo) formándose.\n3. Con los meses disminuirá de tamaño, pero puede quedar un pequeño relieve permanente."
            },
            # --- 30+ NUEVAS CATEGORÍAS AÑADIDAS ---
            
            'cabestrillo': {
                'keywords': ['cabestrillo', 'bandolera', 'inmovilizador', 'cuanto tiempo'],
                'respuesta': "🩹 **USO DEL CABESTRILLO:**\n✅ **Tiempo:** 2-4 semanas mínimo (tu médico decide)\n**Cómo usarlo correctamente:**\n- El codo debe estar a 90°\n- El antebrazo debe quedar horizontal\n- Ajusta la correa para que no cuelgue el brazo\n⚠️ **Retíralo solo para:**\n- Baño (con cuidado)\n- Ejercicios autorizados\n- Vestirte\n**Truco:** Ponlo sobre la ropa para evitar rozaduras en el cuello."
            },
            
            'hinchazon': {
                'keywords': ['hinch', 'inflam', 'edema', 'gordo'],
                'respuesta': "💧 **HINCHAZÓN NORMAL:**\n✅ Es común que el hombro y la zona de la clavícula se hinchen las primeras 48-72 horas.\n**Cómo reducirla:**\n- Hielo 20 minutos cada 2 horas (primeros 3 días)\n- Mantén el brazo en cabestrillo\n- Duerme semi-sentado\n- Mueve los dedos constantemente\n⚠️ Si la hinchazón aumenta después de una semana o está muy caliente, consulta."
            },
            
            'infeccion': {
                'keywords': ['infec', 'pus', 'fiebre', 'rojo', 'caliente'],
                'respuesta': "🚨 **SIGNOS DE INFECCIÓN:**\n⚠️ Ve a urgencias si tienes:\n- Fiebre mayor a 38°C\n- Enrojecimiento que se extiende desde la herida\n- Pus o líquido con mal olor\n- Dolor que empeora en lugar de mejorar\n- Zona muy caliente al tacto\n- Separación de los bordes de la herida\n**La infección puede aparecer 5-10 días después de la cirugía.**"
            },
            
            'tiempo_recuperacion': {
                'keywords': ['cuanto tiempo', 'cuando estare bien', 'recuperacion total'],
                'respuesta': "📅 **TIEMPOS DE RECUPERACIÓN:**\n**Consolidación ósea completa:**\n- Niños: 3-6 semanas\n- Adultos: 8-12 semanas\n- Mayores de 60: hasta 16 semanas\n**Hitos importantes:**\n- Semana 2: Retiro de puntos\n- Semana 4-6: Puedes dejar el cabestrillo\n- Semana 6-8: Inicio de fisioterapia activa\n- Mes 3: Retorno a actividades normales\n- Mes 6: Deportes sin contacto\n⚠️ Cada persona es diferente."
            },
            
            'ejercicios_pendulo': {
                'keywords': ['ejercicio pendulo', 'penduleo', 'balanceo'],
                'respuesta': "🔄 **EJERCICIOS DE PÉNDULO:**\n(Solo cuando el médico lo autorice - generalmente semana 2-3)\n1. Inclínate hacia adelante apoyándote con el brazo sano\n2. Deja colgar el brazo operado como un péndulo\n3. Balancea suavemente adelante-atrás (10 veces)\n4. Luego lado a lado (10 veces)\n5. Finalmente círculos pequeños (5 cada lado)\n✅ 3 series al día\n⚠️ NO fuerces. El movimiento viene de las caderas, no del hombro."
            },
            
            'ejercicios_escap': {
                'keywords': ['ejercicio escapula', 'omplato', 'espalda'],
                'respuesta': "💪 **EJERCICIOS ESCAPULARES:**\n(Fase 3-6 semanas)\n**Retracción escapular:**\n1. Sentado con espalda recta\n2. Lleva los hombros hacia atrás juntando omóplatos\n3. Mantén 5 segundos\n4. Relaja\n5. Repite x15\n**En la pared:**\n1. Apoya la mano sana en pared\n2. Empuja suavemente activando la escápula\n3. Mantén 10 segundos x10\n✅ Estos ejercicios previenen rigidez."
            },
            
            'fisioterapia': {
                'keywords': ['fisio', 'terapia', 'rehabilit', 'kine'],
                'respuesta': "🏥 **FISIOTERAPIA:**\n**¿Cuándo empezar?** Semana 6-8 (cuando el médico autorice)\n**Qué esperar:**\n- Masaje de cicatriz\n- Movilizaciones pasivas\n- Ejercicios de rango de movimiento\n- Fortalecimiento progresivo\n- Corrección postural\n⚠️ **IMPORTANTE:** Muchas fracturas de clavícula NO necesitan fisioterapia formal si haces los ejercicios en casa. Tu médico te dirá."
            },
            
            'medicamentos': {
                'keywords': ['medicamento', 'analgesico', 'pastilla', 'dolor'],
                'respuesta': "💊 **MEDICAMENTOS:**\n**Primeros 5-7 días:**\n- Analgésico fuerte (tramadol, codeína)\n- Antiinflamatorio (ibuprofeno, diclofenac)\n- Protector gástrico\n**Después:**\n- Paracetamol según necesidad\n✅ **Toma con comida**\n⚠️ Los opioides causan:\n- Estreñimiento (bebe mucha agua)\n- Somnolencia (no conduzcas)\n- Náuseas\n**Si tienes efectos secundarios fuertes, consulta.**"
            },
            
            'trabajo': {
                'keywords': ['trabajo', 'laboral', 'oficina', 'empleo'],
                'respuesta': "💼 **RETORNO AL TRABAJO:**\n**Trabajo de escritorio:** 2-3 semanas (con limitaciones)\n**Trabajo manual ligero:** 6-8 semanas\n**Trabajo pesado (construcción, carga):** 3-4 meses\n✅ **Adaptaciones:**\n- Pide silla ergonómica\n- Teclado y mouse accesibles para una mano\n- Breaks frecuentes\n- Evita cargar peso\n⚠️ Necesitas certificado médico de baja."
            },
            
            'conducir': {
                'keywords': ['conducir', 'manejar', 'carro', 'auto'],
                'respuesta': "🚗 **CONDUCIR:**\n❌ **NO conduzcas hasta:**\n- Puedas moverte sin cabestrillo\n- Tengas fuerza para girar el volante\n- Puedas hacer movimientos bruscos sin dolor\n- No tomes analgésicos fuertes\n**Generalmente:** 4-6 semanas mínimo\n⚠️ **Clavícula derecha:** Más difícil por el cinturón de seguridad\n**Truco:** Pon una toalla entre el cinturón y la clavícula.\n✅ Practica en un estacionamiento vacío primero."
            },
            
            'deporte': {
                'keywords': ['deporte', 'gimnasio', 'ejercicio', 'futbol', 'basket'],
                'respuesta': "⚽ **RETORNO AL DEPORTE:**\n**Natación (estilo libre):** 8-10 semanas\n**Ciclismo (bici estática):** 6-8 semanas\n**Correr:** 8-10 semanas\n**Gym (peso ligero):** 10-12 semanas\n**Deportes de contacto:** 4-6 meses\n**Ciclismo de montaña/moto:** 6 meses\n⚠️ **NUNCA vuelvas sin:**\n- Rango completo de movimiento\n- Sin dolor al mover el hombro\n- Autorización médica\n**Usa protección acolchada en deportes de contacto.**"
            },
            
            'placas_tornillos': {
                'keywords': ['placa', 'tornillo', 'metal', 'titanio', 'quitar'],
                'respuesta': "🔩 **PLACAS Y TORNILLOS:**\n**¿Se quedan para siempre?**\nGeneralmente SÍ. Son de titanio biocompatible.\n**¿Cuándo se retiran?**\n- Si la placa es muy prominente y molesta\n- Si causa irritación de piel\n- Si el paciente lo solicita (raramente necesario)\n- Mínimo 12-18 meses después\n**¿Se sienten?** Sí, la clavícula es superficial. Es normal sentir el borde de la placa.\n**¿Suenan en aeropuertos?** Raramente. Lleva tu informe médico.\n✅ El 95% de pacientes nunca necesita retirarlas."
            },
            
            'sensibilidad': {
                'keywords': ['dormido', 'entumec', 'adormec', 'sensibilidad'],
                'respuesta': "⚡ **PÉRDIDA DE SENSIBILIDAD:**\n✅ **ES NORMAL:** Sentir la zona por encima de la incisión adormecida o con hormigueo.\n**Causa:** Nervios cutáneos pequeños se cortan durante la cirugía.\n**Recuperación:**\n- Puede tardar 6-12 meses\n- En algunos casos es permanente (solo cosmético, no funcional)\n- La sensación mejora gradualmente\n⚠️ **Consulta si:** El entumecimiento se extiende a la mano o dedos (puede indicar otro problema)."
            },
            
            'callo_oseo': {
                'keywords': ['callo', 'masa', 'hueso nuevo', 'consolidacion'],
                'respuesta': "🦴 **CALLO ÓSEO:**\n**¿Qué es?** El hueso nuevo que se forma para unir la fractura.\n**Etapas:**\n- Semana 1-2: Hematoma y tejido blando\n- Semana 2-6: Callo blando (cartílago)\n- Semana 6-12: Callo duro (hueso)\n- Mes 3-12: Remodelación\n**¿Se ve?** SÍ, forma un bulto visible.\n**¿Desaparece?** Parcialmente. El bulto se reduce pero puede quedar un relieve permanente.\n✅ Es señal de buena curación."
            },
            
            'pseudoartrosis': {
                'keywords': ['no pega', 'no consolida', 'no une', 'pseudoartrosis'],
                'respuesta': "⚠️ **PSEUDOARTROSIS (NO CONSOLIDACIÓN):**\n**¿Qué es?** Cuando el hueso no se une después de 4-6 meses.\n**Factores de riesgo:**\n- Fumar (aumenta riesgo 3x)\n- Diabetes\n- Desplazamiento severo\n- Infección\n- No seguir indicaciones\n**Síntomas:**\n- Dolor persistente en la fractura\n- Movimiento anormal en la clavícula\n- Debilidad\n**Tratamiento:** Generalmente requiere nueva cirugía con injerto óseo.\n✅ **Prevención:** NO fumes y sigue todas las indicaciones."
            },
            
            'tabaco': {
                'keywords': ['fumar', 'cigarro', 'tabaco', 'nicotina'],
                'respuesta': "🚭 **TABACO Y RECUPERACIÓN:**\n❌ **CRÍTICO:** El tabaco reduce el flujo sanguíneo al hueso.\n**Riesgos si fumas:**\n- 3x más probabilidad de pseudoartrosis\n- Retraso de consolidación (2-3 meses extra)\n- Mayor riesgo de infección\n- Peor cicatrización de herida\n✅ **DEBES DEJAR DE FUMAR:**\n- Mínimo 6-8 semanas\n- Idealmente permanentemente\n**Alternativas:** Parches de nicotina (consulta antes), chicles sin nicotina, vaporizadores (tampoco recomendados)"
            },
            
            'cuando_pisar': {
                'keywords': ['cuando peso', 'cuando cargo', 'cuando levanto'],
                'respuesta': "💪 **CUÁNDO PUEDES CARGAR PESO:**\n**Actividades ligeras con el brazo:**\n- Semana 2-3: Escribir, usar mouse\n- Semana 4-6: Cargar taza, plato\n- Semana 6-8: Hasta 2-3 kg (botella de agua)\n**Carga moderada:**\n- Mes 3: Hasta 5 kg (bolsa pequeña)\n- Mes 4: Hasta 10 kg (bolsa de compras)\n**Carga completa:**\n- Mes 4-6: Sin límite (si no duele)\n⚠️ **NUNCA hagas:**\n- Dominadas\n- Press de banca\n- Levantamiento por encima de la cabeza\n**Hasta que el médico lo autorice (generalmente 4-6 meses).**"
            },
            
            'citas_control': {
                'keywords': ['cita', 'control', 'revision', 'radiografia'],
                'respuesta': "📋 **CALENDARIO DE CITAS:**\n**Típico:**\n- Día 10-14: Retiro de puntos\n- Semana 4-6: Primera radiografía de control\n- Semana 8-10: Segunda radiografía\n- Mes 3: Evaluación de consolidación\n- Mes 6: Control final\n**En cada cita revisan:**\n- Herida y cicatriz\n- Movilidad del hombro\n- Progreso de consolidación (rayos X)\n- Posibles complicaciones\n⚠️ **NO faltes a ninguna. Son cruciales.**"
            },
            
            'dolor_cuello': {
                'keywords': ['cuello', 'cervical', 'nuca', 'contractura'],
                'respuesta': "🔴 **DOLOR DE CUELLO:**\n**Causa:** Postura anormal por proteger el hombro + tensión del cabestrillo.\n✅ **Soluciones:**\n- Calor local (bolsa de agua caliente)\n- Masaje suave con crema\n- Ejercicios de estiramiento cervical suave\n- Ajusta la correa del cabestrillo (puede estar muy tensa)\n- Coloca una toalla enrollada bajo la correa del cabestrillo\n**Ejercicio:** Inclina cabeza hacia cada lado 10 segundos x3\n⚠️ Si el dolor es intenso o baja por el brazo, consulta."
            },
            
            'cosquilleo_dedos': {
                'keywords': ['dedos', 'hormigueo dedos', 'mano dormida'],
                'respuesta': "⚡ **HORMIGUEO EN DEDOS:**\n⚠️ **Causas posibles:**\n1. Cabestrillo muy apretado (más común)\n2. Hinchazón que comprime nervios\n3. Postura del hombro\n4. Lesión nerviosa (raro)\n✅ **Qué hacer:**\n- Afloja el cabestrillo\n- Mueve dedos y muñeca constantemente\n- Quítate anillos y pulseras\n- Eleva la mano sobre almohada al dormir\n🚨 **Ve a urgencias si:**\n- Hormigueo no mejora al aflojar cabestrillo\n- Mano está fría y pálida\n- No puedes mover los dedos"
            },
            
            'cicatriz': {
                'keywords': ['cicatriz', 'marca', 'queloide', 'fea'],
                'respuesta': "🩹 **CUIDADO DE LA CICATRIZ:**\n**Primeras 2 semanas:** Solo limpieza suave, mantén seca\n**Semana 2-8:**\n- Masajea con crema hidratante 2x/día\n- Movimientos circulares 5 minutos\n- Ayuda a que quede plana\n**Mes 2-6:**\n- Protege del sol (bloqueador FPS 50+)\n- Continúa masajes\n- Usa gel de silicona si es queloide\n**Cicatriz madura:** 12-18 meses\n✅ **Truco:** Aceite de rosa mosqueta o vitamina E ayudan.\n⚠️ Si se pone muy roja, elevada o pica mucho: puede ser queloide. Consulta."
            },
            
            'crujidos': {
                'keywords': ['cruje', 'truena', 'crepita', 'chasquido'],
                'respuesta': "🔊 **RUIDOS AL MOVER:**\n✅ **Normal si:**\n- Es un crujido suave sin dolor\n- Aparece al empezar a mover el hombro (semana 3-6)\n- Disminuye con el tiempo\n**Causa:** Tejido cicatrizal, tendones deslizándose, pequeñas adherencias.\n⚠️ **Consulta si:**\n- El crujido es muy fuerte y doloroso\n- Sientes que algo se mueve de lugar\n- Va acompañado de debilidad súbita\n**Puede indicar:** Aflojamiento de placa, ruptura de tornillo (raro)."
            },
            
            'moretones': {
                'keywords': ['moreton', 'hematoma', 'morado', 'azul'],
                'respuesta': "🟣 **MORETONES:**\n✅ **Completamente normal:** La sangre de la cirugía baja por gravedad.\n**Evolución típica:**\n- Día 2-3: Aparece morado oscuro\n- Día 5-7: Se extiende al pecho, brazo, pecho\n- Semana 2: Cambia a amarillo-verde\n- Semana 3-4: Desaparece\n**No indica:**\n- Mala cirugía\n- Complicación\n- Sangrado interno actual\n✅ Aplica árnica en gel para acelerar absorción.\n⚠️ **Consulta solo si:** El moretón aumenta después de 5 días + dolor intenso."
            },
            
            'frio_calor': {
                'keywords': ['hielo', 'calor', 'frio', 'compresas'],
                'respuesta': "❄️🔥 **TERAPIA TÉRMICA:**\n❄️ **HIELO (primeros 5-7 días):**\n- 20 minutos cada 2 horas\n- Reduce inflamación y dolor\n- Envuelto en toalla (no directo)\n- Especialmente después de ejercicios\n🔥 **CALOR (después de 2 semanas):**\n- Mejora rigidez muscular\n- 15-20 minutos antes de ejercicios\n- Bolsa de agua caliente o parche térmico\n- Para cuello y espalda contracturados\n⚠️ **NUNCA calor en fase aguda (puede aumentar inflamación).**"
            },
            
            'diferencia_hombros': {
                'keywords': ['hombros diferentes', 'asimetria', 'uno mas bajo'],
                'respuesta': "⚖️ **ASIMETRÍA DE HOMBROS:**\n✅ **Puede ser normal:**\n- Hombro operado puede quedar ligeramente más bajo\n- O más adelantado\n- Debido a acortamiento mínimo del hueso\n**Diferencia aceptable:** Hasta 2cm\n**Mejora con:** Fisioterapia y fortalecimiento\n⚠️ **Consulta si:**\n- La diferencia es muy notoria (>3cm)\n- Afecta función del brazo\n- Empeora en lugar de mejorar\n**En algunos casos puede requerir cirugía correctiva, pero es raro.**"
            },
            
            'relaciones_sexuales': {
                'keywords': ['sexo', 'sexual', 'pareja', 'intim'],
                'respuesta': "❤️ **ACTIVIDAD SEXUAL:**\n✅ **Puedes retomarla cuando:**\n- No tengas dolor intenso (generalmente 2-3 semanas)\n- Puedas moverte sin cabestrillo por períodos cortos\n**Recomendaciones:**\n- Posiciones que no carguen peso en el brazo operado\n- Tu pareja arriba (si es el caso)\n- Evita apoyarte sobre el brazo afectado\n- Usa almohadas para sostener el brazo\n- Comunica si algo duele\n⚠️ **NO hagas:** Posiciones que requieran cargar peso, alcanzar por encima de la cabeza, o movimientos bruscos."
            },
            
            'clima_lluvia': {
                'keywords': ['clima', 'lluvia', 'frio', 'humedad'],
                'respuesta': "🌦️ **CLIMA Y DOLOR:**\n**¿El clima afecta?** SÍ, muchos pacientes reportan más dolor con:\n- Cambios de presión atmosférica\n- Frío intenso\n- Humedad alta\n**Por qué:** Cambios de presión afectan tejidos inflamados\n✅ **Qué hacer:**\n- Mantén el hombro abrigado\n- Calor local ayuda\n- Toma analgésicos antes de cambios de clima\n- Aumenta ejercicios de movilidad\n**Mejora:** Este fenómeno disminuye tras 6-12 meses."
            },
            
            'anillos_joyas': {
                'keywords': ['anillo', 'pulsera', 'reloj', 'joya'],
                'respuesta': "💍 **ANILLOS Y JOYAS:**\n❌ **NO uses anillos ni pulseras en el brazo operado:**\n- Primeras 4-6 semanas\n- La hinchazón baja por el brazo\n- Puede comprimir dedos\n- Difícil de quitar si se hinchan\n✅ **Puedes usar:**\n- En el otro brazo sin problema\n- Collares (cuida que no rocen la herida)\n**Señal de alarma:** Si un anillo que usabas antes ya no entra fácil, aún hay hinchazón."
            },
            
            'ninos_cargar': {
                'keywords': ['niño', 'bebe', 'hijo', 'cargar'],
                'respuesta': "👶 **CARGAR NIÑOS:**\n❌ **NO cargues niños/bebés:**\n- Primeras 8-10 semanas\n- Peso excesivo para la consolidación\n**Alternativas:**\n- Siéntate y que suban a tu regazo\n- Usa el brazo sano para abrazar (suave)\n- Pide ayuda a familia\n- Crea espacios de juego sentados\n✅ **Después de 10-12 semanas:**\n- Niños pequeños (<8kg) con el brazo sano\n- Gradualmente con ambos brazos\n**El peso puede desplazar la fractura o aflojar el material.**"
            },
            
            'mascotas': {
                'keywords': ['perro', 'gato', 'mascota'],
                'respuesta': "🐕 **CUIDADO CON MASCOTAS:**\n⚠️ **Riesgos:**\n- Perros pueden jalar correa y lesionarte\n- Saltos inesperados al hombro\n- Arañazos en la herida (gatos)\n✅ **Precauciones:**\n- NO pasees perros primeras 8 semanas\n- Mantén gatos calmados\n- Evita que salten a tu hombro\n- Pide ayuda para alimentarlos si requiere cargar peso\n**Después de consolidación pueden abrazar y jugar normalmente.**"
            },
            
            'ansiedad_depresion': {
                'keywords': ['ansie', 'depre', 'triste', 'estres', 'frustra'],
                'respuesta': "🧠 **SALUD MENTAL:**\n✅ **Sentimientos normales:**\n- Frustración por no poder usar el brazo\n- Ansiedad por la recuperación\n- Tristeza por limitaciones\n- Irritabilidad\n**Qué hacer:**\n- Establece metas pequeñas semanales\n- Mantén contacto social\n- Pide ayuda cuando la necesites\n- Practica respiración profunda\n- Considera terapia psicológica si es severo\n**La dependencia temporal es difícil pero pasará.**"
            },
            
            'viajar': {
                'keywords': ['viajar', 'avion', 'vuelo', 'viaje'],
                'respuesta': "✈️ **VIAJES:**\n**En avión (primeras 6 semanas):**\n- Lleva informe médico\n- Solicita asiento de pasillo\n- Mantén cabestrillo puesto\n- Mueve dedos constantemente (circulación)\n- Pide ayuda para equipaje en compartimento superior\n**En carro:**\n- Pasajero, NO conductor (mínimo 4-6 semanas)\n- Toalla entre cinturón y clavícula\n- Breaks cada hora para estirar\n✅ Espera mínimo 3 semanas antes de viajes largos."
            },
            
            'suplementos': {
                'keywords': ['suplemento', 'vitamina', 'calcio'],
                'respuesta': "💊 **SUPLEMENTOS ÚTILES:**\n✅ **Recomendados:**\n- **Calcio + Vitamina D:** 1000mg/día (hueso)\n- **Vitamina C:** 500mg/día (cicatrización)\n- **Colágeno hidrolizado:** 10g/día (opcional)\n- **Proteína:** Si no comes suficiente\n⚠️ **Evita:**\n- Megadosis sin supervisión\n- Suplementos que adelgacen sangre (sin consultar)\n**Consulta a tu médico antes de tomar suplementos si tienes condiciones médicas.**"
            },
            
            'peso_perder': {
                'keywords': ['adelgazar', 'peso', 'engordar', 'dieta'],
                'respuesta': "⚖️ **CONTROL DE PESO:**\n**Riesgo:** Subir de peso por inactividad\n✅ **Dieta durante recuperación:**\n- Proteínas para cicatrización (pollo, pescado, huevo)\n- Calcio (lácteos, almendras)\n- Vitamina C (cítricos, kiwi)\n- Fibra para evitar estreñimiento\n❌ **Reduce:**\n- Harinas refinadas\n- Dulces y azúcares\n- Grasas saturadas\n**Ejercicio:** Camina 20-30 minutos diarios (ayuda sin afectar clavícula)"
            },
            
            'dudas_urgentes': {
                'keywords': ['urgencia', 'emergencia', 'cuando hospital'],
                'respuesta': "🚨 **CUÁNDO IR A URGENCIAS:**\n**VE INMEDIATAMENTE si:**\n- Dolor súbito muy intenso en la clavícula\n- Sientes/escuchas un 'crack' o ruptura\n- La herida sangra abundantemente\n- Fiebre mayor a 38.5°C\n- Pérdida súbita de sensibilidad en brazo/mano\n- Mano fría, pálida o azulada\n- Pus o mal olor en herida\n- Hinchazón súbita y excesiva\n- Dificultad para respirar (raro, puede ser neumotórax)\n**NO esperes. Mejor prevenir complicaciones.**"
            },
            'ejercicios_permitidos': {
                'keywords': ['que ejercicio puedo', 'puedo hacer ejercicio', 'mantenerme activo', 'que puedo hacer'],
                'respuesta': "✅ **EJERCICIOS QUE SÍ PUEDES HACER:**\n**Semanas 0-4 (con cabestrillo):**\n- Caminar 20-30 minutos diarios\n- Sentadillas (sin peso)\n- Ejercicios de piernas sentado\n- Abdominales isométricos (sin levantar tronco)\n**Semanas 4-8:**\n- Bicicleta estática (manubrio alto)\n- Caminadora\n- Sentadillas con peso ligero\n- Ejercicios de core suaves\n**Después de 8 semanas:**\n- Elíptica\n- Remo (si médico autoriza)\n- Yoga modificado (sin posturas de brazo)\n❌ **EVITA:**\n- Flexiones, dominadas, burpees\n- Levantamiento de peso con brazos\n- Nadar (hasta que médico autorice)\n**Mantente activo sin comprometer la clavícula.**"
            },
            "ejercicios_rehabilitacion": {
                'keywords': ["ejercicios", "fisioterapia", "rehabilitación", "movimientos permitidos", "cuándo fisioterapia"],
                'respuesta': "✅ **EJERCICIOS Y REHAB:**\n**Semanas 0-4:** Péndulo circular (10 rep x3/día), isométricos suaves .\n**Semanas 4-8:** Fisioterapia: flexión asistida, rotación con banda ligera.\n**Después 8 semanas:** Fortalecimiento (pesas 1-2kg), yoga modificado.\n**Tiempo total:** 6-12 semanas plena movilidad.\n❌ **EVITA:** Deportes contacto hasta 3-6 meses."
    },
            'mochila': {
                'keywords': ['mochila', 'bolso', 'peso', 'cargar'],
                'respuesta': "🎒 **CARGAS:**\n1. No uses mochilas en los dos hombros por 3 meses.\n2. Si necesitas llevar algo, usa una bandolera cruzada sobre el hombro SANO.\n3. No cargues bolsas de compras con el brazo operado."
            }
        },

        # ---------------------------------------------------------
        # 💪 HOMBRO (Húmero Proximal)
        # ---------------------------------------------------------
        'hombro': {
            'info_clave': "🧣 Inmovilizador. 🏋️ Ejercicios pendulares. 😴 Dormir en sillón.",
            
            # --- INFO ORIGINAL (MANTENIDA) ---
            'dolor_especifico': {
                'keywords': ['dolor', 'duele', 'intenso', 'noche'],
                'respuesta': "💊 **DOLOR DE HOMBRO:** Suele ser intenso, especialmente de noche. Toma la medicación pautada AUNQUE no te duela mucho al principio, es más fácil prevenir el dolor que quitarlo. El hielo es fundamental (20 min cada 4h)."
            },
            'ejercicio': {
                'keywords': ['ejercicio', 'pendulo', 'movimiento', 'terapia'],
                'respuesta': "💪 **EJERCICIOS PENDULARES:** \n1. Inclina el tronco adelante apoyando la mano sana en una mesa. \n2. Deja el brazo operado 'colgando muerto'. \n3. Mueve el cuerpo para que el brazo haga círculos solos (como un péndulo). \n⚠️ NO uses la fuerza del hombro para levantar el brazo."
            },
            'cuidado_herida': {
                'keywords': ['limpi', 'curar', 'herida', 'puntos', 'grapas', 'lavar', 'axila', 'sobaquo'],
                'respuesta': "🩹 **HERIDA DE HOMBRO:** \n1. Lava la incisión con agua y jabón neutro, deja correr el agua. \n2. **ZONA CRÍTICA:** La axila. Como tienes el brazo pegado, la axila acumula bacterias. Lávala inclinándote hacia el lado sano y seca MUY BIEN para evitar hongos que puedan infectar la herida cercana. \n❌ No uses desodorante sobre los cortes."
            },
            'baño': {
                'keywords': ['bañ', 'ducha', 'aseo', 'lavar'],
                'respuesta': "🚿 **BAÑO:** Igual que en clavícula: lávate inclinándote. \n⚠️ **Importante:** Seca muy bien la axila dando toquecitos, no frotes. La humedad en la axila (que está cerrada todo el día) provoca hongos y mal olor."
            },
            'dormir': {
                'keywords': ['dormir', 'noche', 'sueño', 'posicion'],
                'respuesta': "😴 **DORMIR:** Obligatorio dormir **semi-sentado** o en sillón. Pon una almohada debajo del antebrazo y codo para que el brazo quede apoyado 'como en un reposabrazos' y no tire del hombro hacia abajo."
            },
            'comida': {
                'keywords': ['comer', 'comida', 'dieta', 'estrenimiento'],
                'respuesta': "💧 **DIETA E HIDRATACIÓN:** Los medicamentos para hombro suelen ser fuertes y estriñen mucho. Bebe 2 litros de agua y come fibra. Evita comidas pesadas de noche para poder dormir mejor."
            },
            'alarma': {
                'keywords': ['sensibilidad', 'hormigueo', 'mano', 'fiebre'],
                'respuesta': "🚨 **ALERTA:** Si pierdes sensibilidad en la cara externa del hombro (como si estuviera acorchado) o no puedes mover la muñeca/dedos, avisa al médico (posible afectación nerviosa)."
            },

            # --- INFO NUEVA AÑADIDA (Investigada y Formateada) ---
            'hematoma': {
                'keywords': ['morado', 'moreton', 'negro', 'sangre', 'brazo', 'codo'],
                'respuesta': "🟣 **HEMATOMA BAJANDO:**\n1. Es muy común que aparezca un moretón grande que baja hasta el codo o la muñeca.\n2. Ocurre por gravedad (la sangre vieja baja).\n3. No te asustes, el cuerpo lo reabsorberá en 2-3 semanas."
            },
            'cabestrillo': {
                'keywords': ['cabestrillo', 'inmovilizador', 'quitar', 'tiempo', 'uso'],
                'respuesta': "🧣 **USO DEL INMOVILIZADOR:**\n1. Úsalo las 24 horas (incluso para dormir) las primeras semanas.\n2. Solo retíralo para el aseo y los ejercicios pendulares.\n3. Asegúrate de que el codo esté bien pegado al cuerpo."
            },
            # --- 30+ NUEVAS CATEGORÍAS AÑADIDAS ---
            
            'tiempo_recuperacion': {
                'keywords': ['cuanto tiempo', 'cuando estare bien', 'recuperacion total', 'consolidacion'],
                'respuesta': "📅 **TIEMPOS DE RECUPERACIÓN:**\n**Consolidación ósea:**\n- Callo blando: 3-4 semanas\n- Consolidación inicial: 6-8 semanas\n- Consolidación completa: 12-16 semanas\n**Hitos importantes:**\n- Semana 2: Retiro de puntos\n- Semana 4-6: Puedes dejar inmovilizador gradualmente\n- Semana 6-8: Fisioterapia activa\n- Mes 3-4: Actividades normales ligeras\n- Mes 6-12: Recuperación funcional completa\n⚠️ La edad y osteoporosis alargan estos tiempos."
            },
            
            'ejercicios_fase1': {
                'keywords': ['ejercicio fase inicial', 'primeros ejercicios', 'que puedo hacer'],
                'respuesta': "🔄 **EJERCICIOS FASE 1 (Semanas 0-3):**\n**Solo con autorización médica:**\n1. **Péndulos:** Ya explicado anteriormente\n2. **Puño:** Abre y cierra la mano 20 veces x3 al día\n3. **Muñeca:** Círculos suaves con la muñeca 10 cada lado\n4. **Codo:** Flexión/extensión suave del codo 10 veces\n✅ Estos ejercicios previenen rigidez sin mover el hombro.\n⚠️ TODO sin dolor. Si duele, para."
            },
            
            'ejercicios_fase2': {
                'keywords': ['ejercicio avanzado', 'cuando mover', 'flexion hombro'],
                'respuesta': "💪 **EJERCICIOS FASE 2 (Semanas 4-8):**\n**Con autorización médica:**\n1. **Elevación asistida:** Entrelaza manos, eleva brazos con ayuda del brazo sano\n2. **Pared (arañita):** Camina dedos por pared hacia arriba\n3. **Rotación externa:** Con palo, gira suavemente el hombro\n4. **Polea:** Si tienes, ayuda a ganar altura\n✅ 3 series de 10 repeticiones, 2-3 veces al día\n⚠️ El brazo sano ayuda, NO fuerces con el operado."
            },
            
            'ejercicios_fase3': {
                'keywords': ['ejercicio fortalecimiento', 'pesas', 'bandas', 'fuerza'],
                'respuesta': "🏋️ **EJERCICIOS FASE 3 (Semanas 8-16):**\n**Solo cuando el médico autorice:**\n1. **Banda elástica:** Rotación interna/externa con resistencia\n2. **Pesas ligeras (0.5-1kg):** Elevaciones laterales\n3. **Isométricos:** Empuja contra pared sin mover 5 seg x10\n4. **Fortalecimiento escapular:** Retracción de omóplatos\n✅ Progresa peso MUY gradualmente\n⚠️ Si duele o cruje fuerte, consulta."
            },
            
            'fisioterapia': {
                'keywords': ['fisio', 'rehabilit', 'terapia', 'cuantas sesiones'],
                'respuesta': "🏥 **FISIOTERAPIA:**\n**¿Cuándo empezar?** Semana 3-4 (fase pasiva) y semana 6-8 (fase activa)\n**Qué esperar:**\n- Movilizaciones pasivas (el fisio mueve tu brazo)\n- Masaje de cicatriz y tejidos\n- Ejercicios progresivos supervisados\n- Electroterapia para dolor\n- Estiramientos suaves\n**Duración:** 3-6 meses de sesiones (2-3 veces por semana)\n✅ Es FUNDAMENTAL. Sin fisioterapia, el hombro queda rígido.\n⚠️ Muchas fracturas de hombro necesitan fisioterapia intensiva."
            },
            
            'hombro_congelado': {
                'keywords': ['rigido', 'congelado', 'no mueve', 'capsulitis'],
                'respuesta': "❄️ **HOMBRO CONGELADO (CAPSULITIS):**\n**¿Qué es?** Complicación donde el hombro se pone muy rígido.\n**Factores de riesgo:**\n- Diabetes (riesgo x3)\n- Inmovilización prolongada\n- No hacer ejercicios\n- Edad >50 años\n**Síntomas:**\n- Pérdida progresiva de movimiento\n- Dolor al forzar\n- No puedes peinarte o rascarte la espalda\n**Prevención:**\n- Empieza ejercicios APENAS el médico autorice\n- Sé constante con fisioterapia\n- Mueve el hombro diariamente\n⚠️ Si se congela, la recuperación puede tardar 1-2 AÑOS."
            },
            
            'infeccion': {
                'keywords': ['infec', 'pus', 'fiebre', 'rojo', 'caliente'],
                'respuesta': "🚨 **SIGNOS DE INFECCIÓN:**\n⚠️ Ve a urgencias si tienes:\n- Fiebre mayor a 38°C\n- Enrojecimiento que se extiende desde herida\n- Pus o líquido amarillento/verdoso\n- Mal olor en la herida\n- Dolor que aumenta (no disminuye)\n- Zona muy caliente\n- Separación de bordes de herida\n**Riesgo:** 2-5% de cirugías. Mayor en diabéticos.\n**Prevención:** Higiene perfecta, seca bien la axila."
            },
            
            'medicamentos': {
                'keywords': ['medicamento', 'pastilla', 'analgesico', 'dolor'],
                'respuesta': "💊 **MEDICAMENTOS:**\n**Semana 1-2:**\n- Opioides fuertes (tramadol, oxicodona)\n- Antiinflamatorio (ibuprofeno, diclofenac)\n- Protector gástrico\n- Relajante muscular (opcional)\n**Semana 3+:**\n- Reduce gradualmente opioides\n- Paracetamol según necesidad\n**Efectos secundarios:**\n- Estreñimiento (MUY común)\n- Náuseas\n- Mareos\n- Somnolencia\n✅ Toma con comida. Bebe mucha agua.\n⚠️ NO conduzcas tomando opioides."
            },
            
            'dolor_nocturno': {
                'keywords': ['dolor noche', 'no puedo dormir', 'peor noche'],
                'respuesta': "🌙 **DOLOR NOCTURNO (MUY COMÚN):**\n**¿Por qué duele más de noche?**\n- Al acostarse, aumenta presión en hombro\n- Menos distracciones = más conciencia del dolor\n- Inflamación se acumula\n**Soluciones:**\n- Duerme semi-sentado (45°)\n- Almohada bajo el brazo\n- Toma analgésico 30 min antes de dormir\n- Hielo 20 min antes de acostarte\n- Ambiente fresco (el calor empeora dolor)\n**Este es el dolor MÁS difícil de manejar en hombro. Mejora tras 3-4 semanas.**"
            },
            
            'trabajo': {
                'keywords': ['trabajo', 'laboral', 'oficina', 'empleo'],
                'respuesta': "💼 **RETORNO AL TRABAJO:**\n**Trabajo de escritorio:** 4-6 semanas (con adaptaciones)\n**Trabajo manual ligero:** 8-12 semanas\n**Trabajo pesado (construcción):** 4-6 meses\n**Trabajos sobre cabeza:** 6 meses mínimo\n✅ **Adaptaciones:**\n- Mouse y teclado cerca\n- Monitor a altura correcta\n- Silla con reposabrazos\n- Breaks cada hora\n- Dicta por voz si es posible\n⚠️ Baja médica certificada necesaria."
            },
            
            'conducir': {
                'keywords': ['conducir', 'manejar', 'auto', 'carro'],
                'respuesta': "🚗 **CONDUCIR:**\n❌ **NO conduzcas hasta:**\n- 6-8 semanas mínimo\n- Puedas girar volante sin dolor\n- Puedas hacer maniobra brusca (emergencia)\n- No tomes opioides\n- Médico te autorice\n**Brazo derecho:** Más crítico (cambios, volante)\n**Prueba:** Simula giro brusco sentado. Si duele, NO conduzcas.\n✅ Empieza con trayectos cortos.\n⚠️ Riesgo legal si accidentas bajo medicación."
            },
            
            'deporte': {
                'keywords': ['deporte', 'gimnasio', 'ejercicio', 'natacion'],
                'respuesta': "⚽ **RETORNO AL DEPORTE:**\n**Caminata:** Inmediato (no mueve hombro)\n**Natación (crol suave):** 3-4 meses\n**Gym (máquinas piernas):** 6-8 semanas\n**Gym (pesas brazo):** 4-6 meses\n**Tenis/pádel:** 6-9 meses\n**Deportes de contacto:** 9-12 meses\n**Levantamiento de peso:** 12 meses\n⚠️ **Requisitos:**\n- Rango de movimiento completo\n- Sin dolor\n- Fuerza recuperada 80%+\n- Autorización médica\n**Volver muy pronto = alto riesgo de nueva fractura.**"
            },
            
            'placas_tornillos': {
                'keywords': ['placa', 'tornillo', 'metal', 'clavo', 'quitar'],
                'respuesta': "🔩 **PLACAS Y TORNILLOS:**\n**Tipos de implantes:**\n- Placas bloqueadas con tornillos\n- Clavos endomedulares\n- Agujas Kirschner (temporal)\n**¿Se quedan?** Generalmente SÍ (titanio)\n**¿Cuándo se retiran?**\n- Si molestan (prominentes)\n- Migración de tornillo\n- Dolor persistente\n- Mínimo 12-18 meses después\n**¿Se sienten?** A veces sí, el hombro tiene poca grasa.\n**¿Molestan en detectores?** Raramente.\n✅ 85% de pacientes nunca necesita retirarlos."
            },
            
            'protesis': {
                'keywords': ['protesis', 'protesis invertida', 'reemplazo'],
                'respuesta': "🦾 **PRÓTESIS DE HOMBRO:**\n**¿Cuándo se usa?**\n- Fractura en 3-4 partes\n- Osteoporosis severa\n- Cabeza humeral destrozada\n- Personas mayores >70 años\n**Tipos:**\n- Prótesis parcial (solo cabeza)\n- Prótesis total\n- Prótesis invertida (la más común)\n**Recuperación:**\n- Más rápida que osteosíntesis\n- Menos dolor a largo plazo\n- Limitación de 10-20% movimiento\n**Duración:** 15-20 años\n✅ Resultados generalmente buenos en mayores."
            },
            
            'necrosis_avascular': {
                'keywords': ['necrosis', 'avascular', 'cabeza muerta'],
                'respuesta': "⚠️ **NECROSIS AVASCULAR:**\n**¿Qué es?** La cabeza del húmero muere por falta de riego sanguíneo.\n**Riesgo:** 10-15% de fracturas complejas\n**Factores:**\n- Fractura en 3-4 partes\n- Desplazamiento severo\n- Fractura-luxación\n**Síntomas (aparecen meses después):**\n- Dolor que no mejora\n- Pérdida progresiva de movimiento\n- Crujidos\n**Diagnóstico:** Resonancia magnética\n**Tratamiento:** Puede requerir prótesis\n**No hay forma de prevenirlo, depende del daño vascular inicial.**"
            },
            
            'pseudoartrosis': {
                'keywords': ['no pega', 'no consolida', 'no une'],
                'respuesta': "⚠️ **PSEUDOARTROSIS (NO CONSOLIDACIÓN):**\n**¿Qué es?** El hueso no se une después de 4-6 meses.\n**Incidencia:** 5-10% de fracturas de húmero\n**Factores de riesgo:**\n- Fumar\n- Diabetes\n- Desplazamiento severo\n- Mala fijación\n- No seguir indicaciones\n**Síntomas:**\n- Dolor persistente\n- Movilidad anormal\n- Falta de fuerza\n**Tratamiento:** Nueva cirugía + injerto óseo\n✅ **Prevención:** NO fumes, come bien, sigue fisioterapia."
            },
            
            'tabaco': {
                'keywords': ['fumar', 'cigarro', 'tabaco'],
                'respuesta': "🚭 **TABACO:**\n❌ **MUY CRÍTICO:** El tabaco reduce riego sanguíneo al hueso.\n**Riesgos si fumas:**\n- 3-4x más probabilidad de pseudoartrosis\n- Retraso de consolidación (meses extra)\n- Mayor riesgo de necrosis avascular\n- Peor cicatrización\n- Mayor riesgo de infección\n✅ **DEBES DEJAR:**\n- Mínimo 8-12 semanas\n- Idealmente permanentemente\n**Cada cigarro cuenta. Incluso fumar poco afecta.**\n⚠️ Vapear también afecta (nicotina)."
            },
            
            'citas_control': {
                'keywords': ['cita', 'control', 'revision', 'seguimiento'],
                'respuesta': "📋 **CALENDARIO DE CITAS:**\n**Típico:**\n- Día 10-14: Retiro de puntos\n- Semana 4: Primera radiografía de control\n- Semana 6-8: Evaluación de movilidad\n- Semana 12: Radiografía de consolidación\n- Mes 4-6: Control de progreso funcional\n**En cada cita:**\n- Revisión de herida\n- Radiografías de control\n- Evaluación de movilidad\n- Ajuste de ejercicios\n- Detección de complicaciones\n⚠️ NO faltes. Son vitales para detectar problemas."
            },
            
            'cuando_mover': {
                'keywords': ['cuando puedo mover', 'cuando levanto', 'cuando peso'],
                'respuesta': "💪 **CUÁNDO PUEDES MOVER/CARGAR:**\n**Movimientos pasivos:** Semana 3-4\n**Movimientos activos asistidos:** Semana 6-8\n**Movimientos activos:** Semana 8-12\n**Cargar peso ligero (1-2kg):** Mes 3-4\n**Cargar peso moderado (5kg):** Mes 4-6\n**Actividades normales:** Mes 6\n**Cargas pesadas/deporte:** Mes 9-12\n⚠️ **Depende de:**\n- Tipo de fractura\n- Calidad ósea\n- Tipo de fijación\n**TU MÉDICO decide los tiempos. NO te adelantes.**"
            },
            
            'atrofia_muscular': {
                'keywords': ['atrofia', 'musculo', 'debil', 'flaco', 'perdida fuerza'],
                'respuesta': "💪 **ATROFIA MUSCULAR:**\n✅ **Es NORMAL:**\n- Pierdes 20-30% de masa muscular en 4 semanas\n- El brazo se ve más flaco\n- Menos fuerza\n**Músculos más afectados:**\n- Deltoides (hombro)\n- Bíceps\n- Tríceps\n**Recuperación:**\n- Con fisioterapia: 3-6 meses\n- Vuelve a nivel normal: 6-12 meses\n✅ **Acelera recuperación:**\n- Ejercicios constantes\n- Proteínas en dieta\n- Paciencia\n**La fuerza vuelve, pero lleva tiempo.**"
            },
            
            'edad_avanzada': {
                'keywords': ['mayor', 'anciano', 'tercera edad', 'viejo'],
                'respuesta': "👵👴 **PACIENTES MAYORES (+65 AÑOS):**\n**Desafíos especiales:**\n- Consolidación más lenta (12-20 semanas)\n- Osteoporosis complica fijación\n- Mayor riesgo de hombro congelado\n- Pérdida muscular más rápida\n**Ventajas:**\n- Demanda funcional menor\n- Prótesis invertida funciona muy bien\n- No necesitan movimiento 100%\n✅ **Cuidados:**\n- Fisioterapia MUY importante\n- Suplementos calcio/vitamina D\n- Prevenir caídas (bastón, adaptaciones casa)\n- Apoyo familiar crucial\n**Recuperación completa: 6-12 meses.**"
            },
            
            'diabetes': {
                'keywords': ['diabetes', 'diabetico', 'azucar', 'glucosa'],
                'respuesta': "🩸 **PACIENTES DIABÉTICOS:**\n⚠️ **Mayores riesgos:**\n- Hombro congelado (x5 más probable)\n- Infección (x3)\n- Retraso de consolidación\n- Peor cicatrización\n**Cuidados extra:**\n- Glucosa controlada (<180 mg/dl)\n- Revisa herida DIARIAMENTE\n- Fisioterapia más agresiva (prevenir rigidez)\n- Suplementos de vitamina D\n✅ **Coordinación con endocrinólogo esencial.**\n**El control de glucosa es TAN importante como los ejercicios.**"
            },
            
            'suplementos': {
                'keywords': ['suplemento', 'vitamina', 'calcio', 'proteina'],
                'respuesta': "💊 **SUPLEMENTOS ÚTILES:**\n✅ **Recomendados:**\n- **Calcio + Vitamina D:** 1200mg + 800UI/día (hueso)\n- **Vitamina C:** 500mg/día (cicatrización)\n- **Proteína:** 1.2-1.5g/kg peso (músculo)\n- **Colágeno:** 10g/día (opcional)\n- **Omega 3:** Antiinflamatorio natural\n⚠️ **Especialmente si:**\n- Mayores de 60\n- Osteoporosis\n- Dieta pobre en proteínas\n**Consulta antes si tomas otros medicamentos.**"
            },
            
            'dieta': {
                'keywords': ['comer', 'alimento', 'nutricion', 'peso'],
                'respuesta': "🥗 **DIETA PARA RECUPERACIÓN:**\n✅ **Aumenta:**\n- **Proteínas:** Pollo, pescado, huevo (reparación)\n- **Calcio:** Lácteos, almendras (hueso)\n- **Vitamina C:** Cítricos, kiwi, pimiento (cicatrización)\n- **Vitamina D:** Sol 15 min/día\n- **Fibra:** Avena, ciruelas (estreñimiento)\n❌ **Reduce:**\n- Azúcares (inflaman)\n- Alcohol (interfiere con medicamentos)\n- Comida chatarra\n💧 **Agua:** 2-3 litros/día\n**Una buena nutrición acelera la curación 30-40%.**"
            },
            
            'estrenimiento': {
                'keywords': ['estreñ', 'no evacuo', 'defecar'],
                'respuesta': "💩 **ESTREÑIMIENTO (MUY COMÚN):**\n**Causa:** Opioides + inactividad\n✅ **Soluciones:**\n- Bebe 3 litros agua/día\n- Ciruelas pasas (3-4 al día)\n- Fibra (avena, linaza)\n- Camina 15-20 min al día\n- Laxante suave si >3 días sin evacuar\n**Prevención:** Empieza fibra desde día 1\n⚠️ El estreñimiento puede ser MUY molesto. Atácalo desde el inicio."
            },
            
            'sensibilidad': {
                'keywords': ['dormido', 'entumec', 'hormigueo', 'nervio'],
                'respuesta': "⚡ **ALTERACIONES DE SENSIBILIDAD:**\n✅ **Normal si:**\n- Zona de cicatriz dormida (nervios cutáneos cortados)\n- Mejora gradualmente\n⚠️ **ALERTA si:**\n- Toda la cara externa del hombro sin sensibilidad (nervio axilar)\n- No puedes levantar brazo lateralmente\n- Mano/dedos sin fuerza\n- Dolor eléctrico que baja por brazo\n**Evaluación nerviosa:** EMG después de 6 semanas\n**Recuperación nerviosa:** Puede tardar 3-12 meses\n🚨 **Avisa inmediatamente si pérdida de función.**"
            },
            
            'cicatriz': {
                'keywords': ['cicatriz', 'marca', 'queloide', 'fea'],
                'respuesta': "🩹 **CUIDADO DE CICATRIZ:**\n**Ubicación:** Anterior del hombro o lateral\n**Semanas 0-2:** Solo limpieza, mantén seca\n**Semanas 2-8:**\n- Masaje circular 2x/día con crema\n- Ayuda a ablandar\n- Previene adherencias\n**Mes 2-6:**\n- Protección solar (FPS 50+)\n- Continúa masajes\n- Gel de silicona si es elevada\n**Cicatriz madura:** 12-18 meses\n✅ Aceite rosa mosqueta o vitamina E ayudan.\n**Las cicatrices de hombro suelen quedar discretas.**"
            },
            
            'crujidos': {
                'keywords': ['cruje', 'truena', 'chasquido', 'ruido'],
                'respuesta': "🔊 **RUIDOS AL MOVER:**\n✅ **Normal si:**\n- Crujidos suaves sin dolor\n- Aparecen semana 4-8\n- Disminuyen gradualmente\n**Causa:** Adherencias, callo óseo, tendones\n⚠️ **Consulta si:**\n- Crujido muy fuerte + dolor\n- Sensación de algo suelto\n- Pérdida súbita de fuerza\n**Puede indicar:** Aflojamiento de placa (raro)\n**La mayoría de ruidos son benignos.**"
            },
            'vestirse': {
                'keywords': ['vestir', 'ropa', 'camiseta', 'poner'],
                'respuesta': "👕 **CÓMO VESTIRSE:**\n1. Siéntate en una silla estable.\n2. Inclínate hacia adelante y deja caer el brazo operado.\n3. Introduce primero la manga del brazo operado y súbela hasta el hombro.\n4. Luego introduce el brazo sano y abrocha."
            }
        }
    }

    # 3. FUSIÓN Y SELECCIÓN
    cerebro_seleccionado = bases_datos.get(cirugia_tipo, bases_datos['muneca'])
    cerebro_final = {**interaccion_social, **comun, **cerebro_seleccionado}
    
    return cerebro_final
# ==========================================
# PROCESO 8: ORQUESTADOR RAG + API (CORREGIDO)
# ==========================================
def p8_buscar_respuesta(mensaje, paciente):
    cirugia_tipo = paciente.get('cirugia_tipo', 'general')
    base_conocimiento = p7_obtener_base_conocimiento(cirugia_tipo)
    mensaje_usuario = mensaje.lower()
    
    # Búsqueda exacta por palabras clave
    for tema, datos in base_conocimiento.items():
        # --- CORRECCIÓN CRÍTICA: Ignorar si no es diccionario ---
        if not isinstance(datos, dict):
            continue
            
        palabras = datos.get('keywords', [])
        if any(p in mensaje_usuario for p in palabras):
            return datos['respuesta']
            
    return None

def p8_obtener_info_panel(data):
    cirugia_tipo = data.get('cirugia_tipo', 'general')
    base = p7_obtener_base_conocimiento(cirugia_tipo)
    
    html = '<div class="info-grid">'
    if 'info_clave' in base:
        html += f'''
        <div class="stat-card featured">
            <h4>⭐ REGLAS DE ORO</h4>
            <p style="font-size:1.1em; font-weight:500;">{base['info_clave']}</p>
        </div>'''

    for k, v in base.items():
        if not isinstance(v, dict): continue # Saltamos info_clave
        
        titulo = k.replace('_', ' ').upper()
        texto = v.get('respuesta', '')
        icono = "📌"
        if "bañ" in k or "higien" in k: icono = "🚿"
        elif "dormir" in k: icono = "😴"
        elif "dolor" in k: icono = "💊"
        elif "comida" in k: icono = "🍎"
        elif "herida" in k: icono = "🩹"
        elif "ejercicio" in k or "deporte" in k: icono = "🏋️"
        
        html += f'<div class="stat-card"><h4>{icono} {titulo}</h4><p>{texto}</p></div>'
        
    html += '</div>'
    return jsonify({'status': 'ok', 'html': html})

# ==========================================
# PROCESO 9: REPORTE INTELIGENTE MEJORADO
# ==========================================
def p9_detectar_alerta(mensaje, paciente):
    # (Esta función se mantiene igual, pero la incluyo por contexto)
    cirugia_tipo = paciente.get('cirugia_tipo', 'general')
    nombre = paciente.get('nombres', 'Paciente')
    
    alertas_comunes = [
        (('fiebre' in mensaje and ('39' in mensaje or '40' in mensaje)), "Fiebre alta: Posible infección."),
        (('sangr' in mensaje or 'pus' in mensaje), "Signos de infección o sangrado.")
    ]
    
    alertas_especificas = {
        'muneca': [(('crujido' in mensaje), "Crujidos: Posible problema de inmovilización.")],
        'tobillo': [(('hinchazón' in mensaje and 'mes' in mensaje), "Hinchazón persistente >6 meses.")],
        'hombro': [(('rigidez' in mensaje and 'mes' in mensaje), "Rigidez >3 meses: Riesgo de hombro congelado.")],
        'clavicula': [(('descolgado' in mensaje), "Hombro descolgado.")]
    }

    lista_especifica = alertas_especificas.get(cirugia_tipo, [])
    alertas_a_evaluar = alertas_comunes + lista_especifica
    
    for condicion, msg in alertas_a_evaluar:
        if condicion:
            return {'tipo': 'alerta', 'html': f"🚨 ALERTA {cirugia_tipo.upper()} 🚨<br><br>{nombre}: {msg}<br><br>📞 Llama a urgencias."}
    return None

def p9_generar_reporte(data):
    paciente_in = data.get('paciente', {})
    codigo = paciente_in.get('codigo_acceso')
    paciente_full, _ = obtener_paciente_actualizado(codigo)
    if not paciente_full: paciente_full = paciente_in 

    nombre = f"{paciente_full.get('nombres')} {paciente_full.get('apellidos')}"
    edad = paciente_full.get('edad', '-')
    sintomas_hist = paciente_full.get('historial_sintomas', [])
    tomas_hist = paciente_full.get('historial_tomas', [])
    
    # --- 1. ESTADÍSTICAS ---
    total_registros = len(sintomas_hist)
    promedio_dolor = 0
    dias_fiebre = 0
    tendencia_dolor = "Estable"
    
    if total_registros > 0:
        suma_dolor = sum(r.get('dolor', 0) for r in sintomas_hist)
        promedio_dolor = round(suma_dolor / total_registros, 1)
        dias_fiebre = sum(1 for r in sintomas_hist if r.get('temperatura', 36) > 37.8)
        
        # Calcular tendencia (Comparar últimos 2 registros)
        if total_registros >= 2:
            ultimo = sintomas_hist[-1].get('dolor', 0)
            penultimo = sintomas_hist[-2].get('dolor', 0)
            if ultimo < penultimo: tendencia_dolor = "📉 Mejorando (El dolor disminuye)"
            elif ultimo > penultimo: tendencia_dolor = "📈 Empeorando (El dolor aumenta)"
            else: tendencia_dolor = "➡️ Estable"

    # --- 2. GENERACIÓN DE CONCLUSIONES MÁS INTELIGENTES ---
    conclusiones = []
    adherencia_meds = len(tomas_hist)
    
    # Análisis Dolor
    if promedio_dolor >= 7:
        conclusiones.append("🚨 **CRÍTICO:** El promedio de dolor es alto. Se requiere revisión urgente de la analgesia.")
    elif promedio_dolor >= 4:
        conclusiones.append("⚠️ **MODERADO:** Dolor persistente. Verificar si se están realizando los cuidados posturales (hielo/elevación).")
    else:
        conclusiones.append("✅ **CONTROLADO:** El manejo del dolor es adecuado.")

    # Análisis Medicación
    if adherencia_meds == 0:
        conclusiones.append("⚠️ **MEDICACIÓN:** No hay registros de toma de medicamentos. Es vital para controlar la inflamación.")
    else:
        conclusiones.append(f"💊 **ADHERENCIA:** Se han registrado {adherencia_meds} tomas de medicación correctamente.")

    # Análisis Infección
    if dias_fiebre > 0:
        conclusiones.append(f"🔥 **ALERTA INFECCIOSA:** Se detectaron {dias_fiebre} episodios de fiebre. Vigilar herida por posible infección.")
    
    # Análisis Tendencia
    conclusiones.append(f"📊 **TENDENCIA:** {tendencia_dolor}.")

    # Estado General del Reporte
    estado_clase = "normal"
    if promedio_dolor > 7 or dias_fiebre > 0: estado_clase = "alerta"

    fecha_hoy = datetime.now().strftime("%d/%m/%Y %H:%M")
    
    # --- 3. CONSTRUCCIÓN DEL HTML (ESTRUCTURA CORREGIDA) ---
    html = f"""
    <div id="printableArea" class="reporte-hoja">
        <div class="reporte-header">
            <div style="flex:1;">
                <h1 style="color:#004a7c; margin:0; font-size:24px;">🏥 Informe Clínico de Evolución</h1>
                <p style="margin:5px 0; color:#666;">CareCompanion - Seguimiento Post-Quirúrgico</p>
            </div>
            <div style="text-align:right;">
                <div class="badge-{estado_clase}" style="display:inline-block; padding:5px 10px; border-radius:5px; font-weight:bold;">ESTADO: {estado_clase.upper()}</div>
                <div style="font-size:12px; margin-top:5px; color:#888;">Generado: {fecha_hoy}</div>
            </div>
        </div>

        <hr style="border:1px solid #eee; margin:15px 0;">

        <div style="margin-bottom:20px;">
            <table style="width:100%; border-collapse:collapse;">
                <tr>
                    <td style="padding:5px;"><strong>👤 Paciente:</strong> {nombre}</td>
                    <td style="padding:5px;"><strong>🎂 Edad:</strong> {edad} años</td>
                </tr>
                <tr>
                    <td style="padding:5px;"><strong>🩺 Cirugía:</strong> {paciente_full.get('diagnostico')}</td>
                    <td style="padding:5px;"><strong>📅 Fecha Alta:</strong> {paciente_full.get('fecha_alta')}</td>
                </tr>
            </table>
        </div>

        <div class="reporte-seccion">
            <h3 style="color:#004a7c; border-bottom:2px solid #004a7c; padding-bottom:5px;">💊 Registro de Medicamentos</h3>
            {table_from_list(tomas_hist, ['fecha', 'medicamento', 'accion'], "No hay medicamentos registrados aún.")}
        </div>

        <div class="reporte-seccion">
            <h3 style="color:#004a7c; border-bottom:2px solid #004a7c; padding-bottom:5px;">📝 Bitácora de Síntomas</h3>
            {table_from_list_sintomas(sintomas_hist)}
        </div>

        <div class="reporte-seccion" style="background:#f0f7ff; padding:20px; border-radius:10px; border:1px solid #cce5ff; margin-top:30px;">
            <h3 style="color:#004a7c; margin-top:0;">🧠 Análisis IA </h3>
            <div style="font-size:1.05em; line-height:1.6;">
                {'<br>'.join(conclusiones)}
            </div>
            <div style="margin-top:15px; font-weight:bold; color:#555;">
                Resumen Estadístico: Dolor Promedio: {promedio_dolor}/10 | Fiebre: {dias_fiebre} días.
            </div>
        </div>
    </div>
    """
    return jsonify({'status': 'ok', 'html': html})

# --- FUNCIONES AUXILIARES PARA TABLAS (ESTILO EXCEL) ---
def table_from_list(lista, campos, msg_vacio):
    if not lista: return f"<p><i>{msg_vacio}</i></p>"
    
    # Cabecera
    html = '<table class="report-table" border="1" style="width:100%; border-collapse:collapse; text-align:left;">'
    html += '<thead style="background-color:#0067a3; color:white;"><tr>'
    for c in campos: html += f'<th style="padding:10px;">{c.capitalize()}</th>'
    html += '</tr></thead><tbody>'
    
    # Filas
    for item in reversed(lista[-15:]): # Mostramos los últimos 15
        html += '<tr>'
        for c in campos: 
            val = item.get(c, "-")
            html += f'<td style="padding:8px; border-bottom:1px solid #ddd;">{val}</td>'
        html += '</tr>'
    html += '</tbody></table>'
    return html

def table_from_list_sintomas(lista):
    if not lista: return "<p><i>No hay registros diarios.</i></p>"
    
    html = '<table class="report-table" border="1" style="width:100%; border-collapse:collapse; text-align:left;">'
    html += '<thead style="background-color:#0067a3; color:white;"><tr>'
    html += '<th style="padding:10px;">Fecha y Hora</th>'
    html += '<th style="padding:10px; text-align:center;">Dolor (0-10)</th>'
    html += '<th style="padding:10px; text-align:center;">Temp (°C)</th>'
    html += '<th style="padding:10px;">Síntomas Reportados</th>'
    html += '<th style="padding:10px;">Notas</th>'
    html += '</tr></thead><tbody>'
    
    for item in reversed(lista[-15:]):
        sintomas_str = ", ".join(item.get('sintomas_seleccionados', [])) or "-"
        
        # Color para fiebre o dolor alto
        style_tr = ""
        if item.get('dolor', 0) >= 8 or item.get('temperatura', 36) >= 38:
            style_tr = "background-color:#fff0f0;" # Rojo suave si hay alerta
            
        html += f'<tr style="{style_tr}">'
        html += f'<td style="padding:8px; border-bottom:1px solid #ddd;">{item["fecha"]}</td>'
        html += f'<td style="padding:8px; border-bottom:1px solid #ddd; text-align:center;"><b>{item["dolor"]}</b></td>'
        html += f'<td style="padding:8px; border-bottom:1px solid #ddd; text-align:center;">{item["temperatura"]}</td>'
        html += f'<td style="padding:8px; border-bottom:1px solid #ddd;">{sintomas_str}</td>'
        html += f'<td style="padding:8px; border-bottom:1px solid #ddd;"><i>{item["observaciones"]}</i></td>'
        html += '</tr>'
    html += '</tbody></table>'
    return html
# ==========================================
# RUTAS FLASK
# ==========================================
@app.route('/api/orquestador', methods=['POST'])
def orquestador():
    data = request.get_json()
    accion = data.get('accion')
    
    if accion == 'registrar_paciente': return p5_registrar_paciente(data)
    elif accion == 'validar_codigo_login': return p5_validar_login(data)
    elif accion == 'enviar_chat':
        msg, paciente = p3_preprocesar_chat(data)
        
        # [P9] Filtro Alerta
        alerta = p9_detectar_alerta(msg, paciente)
        if alerta: return jsonify(alerta)
        
        # [P8] RAG
        respuesta = p8_buscar_respuesta(msg, paciente)
        if respuesta: return jsonify({'tipo': 'info_rag', 'html': respuesta})
        
        # [P2] Fallback
        return jsonify({'tipo': 'general_llm', 'html': p2_llm_fallback(msg, paciente)})
        
    elif accion == 'registrar_sintomas': return p6_registrar_sintomas(data)
    elif accion == 'registrar_toma_medicina': return p6_registrar_medicamento(data)
    elif accion == 'obtener_info_rag': return p8_obtener_info_panel(data)
    elif accion == 'generar_reporte': return p9_generar_reporte(data)

    return jsonify({'status': 'error'})

@app.route('/')
def login(): return render_template('login_paciente.html')
@app.route('/registro')
def registro(): return render_template('registro_paciente.html')
@app.route('/panel')
def panel(): return render_template('panel_paciente.html')

if __name__ == '__main__':
    print("--- SISTEMA CARECOMPANION V3.0 LISTO ---")
    app.run(debug=True, port=5000)