"""Las cifras de la portada de cada rol. Las vistas solo eligen el período y pasan el resultado a la plantilla."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone

from citas.models import Cita, EstadoCita, HorarioVeterinario, Servicio
from citas.services import CitaService, EstadisticasService, HorarioService, ServicioService
from cuentas.models import ROLES_DEL_PERSONAL, Roles
from mascotas.models import Mascota
from compartido.graficos import columnas, dona, grafico_de_linea

def variacion(actual, anterior):
    """Cambio frente al período anterior. Sin datos para comparar no se inventa un porcentaje."""
    if anterior == 0:
        return {'texto': f'+{actual} nuevas' if actual else '—', 'tipo': 'nuevo' if actual else 'neutro'}
    cambio = (actual - anterior) * 100 / anterior
    return {'texto': f'{abs(cambio):.1f}%'.replace('.', ','), 'tipo': 'sube' if cambio > 0 else 'baja' if cambio < 0 else 'neutro'}


def por_fecha(fechas, cantidades):
    """La serie de un gráfico de línea como [{fecha, cantidad}]."""
    return [{'fecha': fecha, 'cantidad': cantidad} for fecha, cantidad in zip(fechas, cantidades)]


def saludo(hora):
    if hora < 12:
        return 'Buenos días'
    if hora < 19:
        return 'Buenas tardes'
    return 'Buenas noches'


def por_rol():
    """Cuentas por rol con su porcentaje, para la barra de reparto."""
    cuentas = dict(get_user_model().objects.values_list('rol').annotate(total=Count('pk')))
    total = sum(cuentas.values())
    return total, [
        {'nombre': nombre, 'valor': cuentas.get(valor, 0), 'clase': valor,
         'porcentaje': round(cuentas.get(valor, 0) * 100 / total) if total else 0}
        for valor, nombre in Roles.choices
    ]


class PanelClienteService:
    """La portada del cliente."""

    @staticmethod
    def resumen(cliente):
        """
        - Solo las mascotas de quien inició sesión, sin los bytes de la foto pero sabiendo si tiene una.
        - Qué tan completa está cada ficha: foto, raza, sexo, fecha de nacimiento y peso.
        - La semana actual (lunes a domingo) con hoy marcado, y las próximas 4 citas para la línea de tiempo.
        - Las especies de sus mascotas, sin repetir y en el orden del catálogo (pestañas para filtrar).
        - Para los accesos rápidos: la cita más cercana y cuántos servicios se pueden agendar.
        """
        mascotas = list(Mascota.objects.del_dueno(cliente).con_foto())
        for mascota in mascotas:
            datos = [mascota.tiene_foto, mascota.raza, mascota.sexo, mascota.fecha_nacimiento, mascota.peso_kg]
            mascota.completa = round(sum(1 for dato in datos if dato) * 100 / len(datos))

        hoy = timezone.localdate()
        lunes = hoy - timedelta(days=hoy.weekday())
        proximas = CitaService.proximas_del_cliente(cliente)
        return {
            'mascotas': mascotas,
            'especies': sorted({m.especie for m in mascotas}, key=lambda especie: (especie.orden, especie.nombre)),
            'hoy': hoy,
            'semana': [lunes + timedelta(days=i) for i in range(7)],
            'proximas_citas': proximas,
            'proxima_cita': proximas[0] if proximas else None,
            'servicios_disponibles': ServicioService.agendables().count(),
        }


class PanelVeterinarioService:
    """La portada del veterinario."""

    @staticmethod
    def resumen(veterinario, dias, lunes):
        """
        Las cifras del período (los últimos N días) y la semana del lunes dado: horario y citas por día.

        - Las cifras de los últimos N días (hasta hoy) y del período anterior las calcula el servicio de citas.
        - Las variaciones comparan con el período anterior; sin datos anteriores no se inventa un porcentaje.
        - Mi semana: los 7 días en columnas, con el horario de fondo y las citas reservadas encima.
        - El panel principal cabe en una pantalla: la agenda de hoy y las citas por servicio.
        """
        ahora = timezone.localtime()
        hoy = ahora.date()

        cifras = EstadisticasService.del_veterinario(veterinario, hoy - timedelta(days=dias - 1), hoy)

        return {
            'saludo': saludo(ahora.hour),
            'estadisticas': cifras['actual'],
            'variaciones': {
                nombre: variacion(cifras['actual'][nombre], cifras['anterior'][nombre])
                for nombre in ('citas', 'atendidas', 'no_asistio')
            },
            'servicios_que_atiendo': veterinario.servicios.filter(activo=True).count(),
            'citas_hoy': Cita.objects.filter(veterinario=veterinario, inicio__date=hoy)
            .exclude(estado=EstadoCita.CANCELADA).count(),
            'grafico': grafico_de_linea(cifras['fechas'], cifras['citas_por_dia']),
            'citas_por_dia': por_fecha(cifras['fechas'], cifras['citas_por_dia']),
            'semana': HorarioService.semana_del_veterinario(veterinario, lunes),
            'agenda_hoy': PanelVeterinarioService.agenda_de(veterinario, hoy),
            'por_servicio': PanelVeterinarioService.por_servicio(veterinario, hoy - timedelta(days=dias - 1), hoy),
            'por_registrar': Cita.objects.filter(veterinario=veterinario, estado=EstadoCita.ATENDIDA, consulta__isnull=True).count(),
        }

    @staticmethod
    def agenda_de(veterinario, dia):
        """Las citas del día (sin las canceladas), de la primera a la última."""
        return list(
            CitaService.con_detalle(CitaService.atendidas_por(veterinario).filter(inicio__date=dia))
            .exclude(estado=EstadoCita.CANCELADA).select_related('mascota__especie').order_by('inicio')
        )

    @staticmethod
    def por_servicio(veterinario, desde, hasta):
        """Citas del período por servicio (barras): [{nombre, cantidad, porcentaje}] de más a menos."""
        filas = (
            Cita.objects.filter(veterinario=veterinario, inicio__date__gte=desde, inicio__date__lte=hasta)
            .exclude(estado=EstadoCita.CANCELADA).values('servicio__nombre').annotate(cantidad=Count('pk'))
            .order_by('-cantidad', 'servicio__nombre')
        )
        mayor = max((f['cantidad'] for f in filas), default=0)
        return [{'nombre': f['servicio__nombre'], 'cantidad': f['cantidad'],
                 'porcentaje': round(f['cantidad'] * 100 / mayor) if mayor else 0} for f in filas[:5]]


def pasos_para_abrir_la_agenda():
    """¿La clínica ya puede recibir citas? Veterinarios, servicios con quien los atienda y horarios publicados."""
    hay_veterinarios = get_user_model().objects.filter(rol=Roles.VETERINARIO, is_active=True).exists()
    pasos = [
        {'titulo': 'Registrar a los veterinarios', 'hecho': hay_veterinarios},
        {'titulo': 'Crear los servicios', 'hecho': ServicioService.agendables().exists()},
        {'titulo': 'Publicar los horarios', 'hecho': HorarioVeterinario.objects.filter(
            fecha__gte=timezone.localdate()).exists()},
    ]
    hechos = sum(paso['hecho'] for paso in pasos)
    return {'pasos': pasos, 'pasos_hechos': hechos, 'avance': round(hechos * 100 / len(pasos))}


class PanelAdministradorService:
    """La portada del administrador."""

    @staticmethod
    def resumen(dias):
        """
        Las cifras de la clínica en el período y su comparación con el período anterior del mismo largo.

        Los gráficos son las cuentas nuevas por día del período (línea), las cuentas por rol y las citas de los
        últimos 30 días (donas) y las mascotas por especie (columnas).
        """
        usuarios = get_user_model().objects
        hoy = timezone.localdate()

        desde = hoy - timedelta(days=dias - 1)
        desde_anterior = desde - timedelta(days=dias)

        def en_rango(consulta, campo, inicio, fin):
            return consulta.filter(**{f'{campo}__date__gte': inicio, f'{campo}__date__lte': fin}).count()

        nuevas = en_rango(usuarios.all(), 'date_joined', desde, hoy)
        nuevas_antes = en_rango(usuarios.all(), 'date_joined', desde_anterior, desde - timedelta(days=1))
        mascotas = en_rango(Mascota.objects.all(), 'creado', desde, hoy)
        mascotas_antes = en_rango(Mascota.objects.all(), 'creado', desde_anterior, desde - timedelta(days=1))
        veterinarios = usuarios.filter(rol=Roles.VETERINARIO).count()
        cifras = [
            {'etiqueta': 'Cuentas nuevas', 'icono': 'bi-person-plus', 'valor': nuevas,
             'variacion': variacion(nuevas, nuevas_antes)},
            {'etiqueta': 'Mascotas registradas', 'icono': 'bi-heart', 'valor': mascotas,
             'variacion': variacion(mascotas, mascotas_antes)},
            {'etiqueta': 'Clientes', 'icono': 'bi-people', 'valor': usuarios.filter(rol=Roles.CLIENTE).count(),
             'variacion': None},
            {'etiqueta': 'Veterinarios', 'icono': 'bi-heart-pulse', 'valor': veterinarios, 'variacion': None},
        ]

        fechas = [desde + timedelta(days=i) for i in range(dias)]
        por_dia = {fecha: 0 for fecha in fechas}
        for unido in usuarios.filter(date_joined__date__gte=desde).values_list('date_joined', flat=True):
            fecha = timezone.localtime(unido).date()
            if fecha in por_dia:
                por_dia[fecha] += 1

        total, reparto = por_rol()
        citas = CitaService.resumen_de_la_clinica()
        especies = Mascota.objects.values_list('especie__nombre').annotate(total=Count('pk')).order_by('-total')[:6]
        return {
            'cifras': cifras,
            'grafico': grafico_de_linea(fechas, list(por_dia.values())),
            'cuentas_por_dia': por_fecha(fechas, por_dia.values()),
            'mascotas_por_especie': [{'nombre': nombre, 'cantidad': cantidad} for nombre, cantidad in especies],
            'nuevas_periodo': nuevas,
            'total_usuarios': total,
            'por_rol': reparto,
            'total_mascotas': Mascota.objects.count(),
            'total_veterinarios': veterinarios,
            'citas': citas,
            'dona_roles': dona([(rol['nombre'], rol['valor']) for rol in reparto if rol['valor']]),
            'dona_citas': dona([('Atendidas', citas['atendidas']), ('Próximos 7 días', citas['semana']),
                                ('No asistió', citas['no_asistio']), ('Canceladas', citas['canceladas'])]),
            'columnas_especies': columnas(list(especies)),
            'recientes': usuarios.order_by('-date_joined')[:8],
            **pasos_para_abrir_la_agenda(),
        }


class PanelSuperadminService:
    """La portada del superadministrador."""

    @staticmethod
    def resumen():
        """
        El personal de la clínica: cuántos hay de cada rol, a quién le falta algo y las cuentas recientes.
        «A quién le falta algo» son los veterinarios activos que todavía no pueden recibir citas.
        """
        usuarios = get_user_model().objects
        hoy = timezone.localdate()
        lunes = hoy - timedelta(days=hoy.weekday())
        cuentas = usuarios.aggregate(
            administradores=Count('pk', filter=Q(rol=Roles.ADMINISTRADOR)),
            veterinarios=Count('pk', filter=Q(rol=Roles.VETERINARIO)),
            clientes=Count('pk', filter=Q(rol=Roles.CLIENTE)),
            desactivadas=Count('pk', filter=Q(is_active=False)),
        )
        cifras = [
            {'etiqueta': 'Administradores', 'icono': 'bi-shield-check', 'valor': cuentas['administradores']},
            {'etiqueta': 'Veterinarios', 'icono': 'bi-heart-pulse', 'valor': cuentas['veterinarios']},
            {'etiqueta': 'Clientes', 'icono': 'bi-people', 'valor': cuentas['clientes']},
            {'etiqueta': 'Cuentas desactivadas', 'icono': 'bi-person-dash', 'valor': cuentas['desactivadas']},
        ]

        veterinarios = (
            usuarios.filter(rol=Roles.VETERINARIO, is_active=True)
            .annotate(
                servicios_activos=Count('servicios', filter=Q(servicios__activo=True), distinct=True),
                bloques_semana=Count('horarios', filter=Q(horarios__fecha__range=(lunes, lunes + timedelta(days=6))),
                                     distinct=True),
            )
            .order_by('first_name', 'last_name', 'username')
        )
        pendientes = [
            {'persona': vet, 'falta': ', '.join(falta)}
            for vet in veterinarios
            if (falta := [texto for texto, ok in (('sin servicios', vet.servicios_activos),
                                                   ('sin horario esta semana', vet.bloques_semana)) if not ok])
        ]

        total, reparto = por_rol()
        return {
            'cifras': cifras,
            'total_usuarios': total,
            'por_rol': reparto,
            'pendientes': pendientes,
            'veterinarios_listos': len(veterinarios) - len(pendientes),
            'total_veterinarios_activos': len(veterinarios),
            'servicios_activos': Servicio.objects.filter(activo=True).count(),
            'citas': CitaService.resumen_de_la_clinica(),
            'personal_reciente': usuarios.filter(rol__in=ROLES_DEL_PERSONAL).order_by('-date_joined')[:8],
            **pasos_para_abrir_la_agenda(),
        }
