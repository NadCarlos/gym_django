from django.urls import path

from rehabilitacion.views.inicio.index import(
    IndexView,
    DiagnosticosIndex,
)

from rehabilitacion.views.pacientes_rehab import(
    PacientesRehabList,
    ResumenAsistenciasPacientesRehab,
    PacienteRehabDetail,
    PacienteRehabHistorialAsistencias,
    PacienteRehabFichaPDF,
    PacienteRehabCreate,
    PacienteRehabCreateFromExistent,
    PacienteRehabUpdate,
    PacienteRehabToCsv,
    PacienteRehabSituacionDelete,
    PacienteRehabHistorialSituaciones,
    PacienteRehabSituacionCreate,
    PacienteRehabSituacionUpdate,
    PacienteRehabUltimaSituacion,
    PacienteAltasToCsv,
    AsistenciasPacientesRehabListToCSV,
    PacienteRehabRedirectFromExistent,
    #PacientesRehabBulkAdd,
    PacienteRehabDelete,
    AsistenciasPacientesRehabList,
    PacientesActivosSwap,
)

from rehabilitacion.views.profesional_rehab import(
    ProfesionalRehabList,
    HorasTeoricasProfesionalRehabList,
    ProfesionalRehabDetail,
    ProfesionalRehabCreate,
    ProfesionalRehabCreateFromExistent,
    ProfesionalRehabUpdate,
    ProfesionalRehabDelete,
)

from rehabilitacion.views.tratamiento_profesional_rehab import(
    TratamientoProfesionaRehablList,
    TratamientoProfesionalRehabCreate,
    TratamientoProfesionalRehabDelete,
)

from rehabilitacion.views.rehabilitacion import(
    RehabilitacionCreate,
    RehabilitacionUpdate,
)

from rehabilitacion.views.alta import(
    AltaCreate,
    DiagnosticoEtiologicoByTipoDiscapacidadView,
    AltaDetail,
    AltaTerminate,
    AltaTipoDiscapacidadCreate,
    AltaTipoDiscapacidadList,
    AltaTipoDiscapacidadUpdate,
    AltaTipoDiscapacidadRemove,
    AltaEtiologicoCreate,
    AltaEtiologicoList,
    AltaEtiologicoUpdate,
    AltaEtiologicoRemove,
    AltaFuncionalCreate,
    AltaFuncionalList,
    AltaFuncionalUpdate,
    AltaFuncionalRemove,
)

from rehabilitacion.views.tipos_discapacidad import(
    TipoDiscapacidadList,
    TipoDiscapacidadCreate,
    TipoDiscapacidadUpdate,
    TipoDiscapacidadDelete,
)

from rehabilitacion.views.diagnosticos_etiologicos import(
    DiagnosticosEtiologicosList,
    DiagnosticoEtiologicoCreate,
    DiagnosticoEtiologicoUpdate,
    DiagnosticoEtiologicoDelete,
)

from rehabilitacion.views.diagnosticos_funcionales import(
    DiagnosticoFuncionalList,
    DiagnosticoFuncionalCreate,
    DiagnosticoFuncionalUpdate,
    DiagnosticoFuncionalDelete,
)

from rehabilitacion.views.agenda import (
    AgendaRehabList,
    AgendaProfesionalRehab,
    AgendaPacienteRehab,
    AgendaPacienteRehabToPDF,
    AgendaProfesionalRehabToPDF,
    AgendaPacienteRehabCreate,
    AgendaPacienteRehabUpdate,
    AgendaRehabDelete,
    AgendaPacienteRehabDetail,
    DisponibilidadProfesionalRehabDelete,
    DisponibilidadProfesionalRehabList,
    DisponibilidadProfesionalRehabUpdate,
)

from rehabilitacion.views.turno import (
    TurnoList,
    TurnoCreate,
    TurnoUpdate,
    TurnoEstadoUpdate,
    TurnoPacienteDetailRedirect,
    TratamientosPorProfesionalRehabView,
    TurnoDelete,
    TurnosProfesionalRehabToPDF,
    TurnoUnicoProfesionalRehabToPDF,
    TurnoDetail,
)

from rehabilitacion.views.asistencia import (
    CheckInRehab,
    CheckInRehabErrorDni,
    CheckInRehabErrorAgendaActiva,
    CheckInRehabErrorAsistenciaRegistrada,
    CheckInRehabErrorDiaIncorrecto,
    CheckInRehabManual,
    CheckInRehabAgendaManual,
    CheckInRehabErrorAsistenciaRegistradaManual,
)

from rehabilitacion.views.informe import(
    InformesList,
    InformeCreate,
    InformeUpdate,
    InformeDetail,
    ArchivoCreate,
    ArchivoDelete,
    InformeDelete,
    LinkCreate,
    LinkDelete,
)

from rehabilitacion.views.pacitentes_fisiatria import(
    PacientesFisiatriaList,
    PacienteFisiatriaDetail,
    PacienteFisiatriaCreate,
    PacienteFisiatriaUpdate,
    PacienteFisiatriaCreateFromExistent,
    PacienteFisiatriaRedirectFromExistent,
    PacienteFisiatriaDelete,
)


inicio = [
    path(route='',view=IndexView.as_view(), name='inicio_rehab'),
    path(route='diagnosticos_index',view=DiagnosticosIndex.as_view(), name='diagnosticos_index'),
]

pacientes = [
    path(route='pacientes/list/<state>',view=PacientesRehabList.as_view(), name='pacientes_rehab_list'),
    path(route='pacientes/detail/<int:id>',view=PacienteRehabDetail.as_view(), name='paciente_rehab_detail'),
    path("pacientes/<int:id>/asistencias/", PacienteRehabHistorialAsistencias.as_view(), name="paciente_rehab_historial_asistencias"),
    path(route='pacientes/<int:id>/ficha.pdf',view=PacienteRehabFichaPDF.as_view(), name='paciente_rehab_ficha_pdf'),
    path(route='pacientes/create',view=PacienteRehabCreate.as_view(), name='paciente_rehab_create'),
    path(route='pacientes/create_from_existent',view=PacienteRehabCreateFromExistent.as_view(), name='paciente_rehab_create_from_existent'),
    path(route='pacientes/update/<int:id>',view=PacienteRehabUpdate.as_view(), name='paciente_rehab_update'),
    path(route='pacientes/<int:id>/situacion/ultima',view=PacienteRehabUltimaSituacion.as_view(), name='paciente_rehab_situacion_ultima'),
    path(route='pacientes/<int:id>/situacion/historial',view=PacienteRehabHistorialSituaciones.as_view(), name='paciente_rehab_situacion_historial'),
    path(route='pacientes/<int:id>/situacion/create',view=PacienteRehabSituacionCreate.as_view(), name='paciente_rehab_situacion_create'),
    path(route='pacientes/<int:id>/situacion/<int:situacion_id>/update',view=PacienteRehabSituacionUpdate.as_view(), name='paciente_rehab_situacion_update'),
    path(route='pacientes/<int:id>/situacion/<int:situacion_id>/delete',view=PacienteRehabSituacionDelete.as_view(), name='paciente_rehab_situacion_delete'),
    path(route='pacientes/to_csv/<int:id>',view=PacienteRehabToCsv.as_view(), name='paciente_rehab_to_csv'),
    path(route='pacientes/altas_to_csv/<int:id>',view=PacienteAltasToCsv.as_view(), name='paciente_altas_rehab_to_csv'),
    path(route='pacientes/asistencias_to_csv/',view=AsistenciasPacientesRehabListToCSV.as_view(), name='pacientes_asistencias_to_csv'),
    path(route='pacientes/redirect_from_existent',view=PacienteRehabRedirectFromExistent.as_view(), name='paciente_rehab_redirect_from_existent'),
    #path(route='pacientes/bulk_add',view=PacientesRehabBulkAdd.as_view(), name='bulk_add'),
    #path(route='pacientes/pacientes_activos_swap',view=PacientesActivosSwap.as_view(), name='pacientes_activos_swap'),
    path(route='pacientes/delete/<int:id>',view=PacienteRehabDelete.as_view(), name='paciente_rehab_delete'),
    path("pacientes/resumen_asistencias/", ResumenAsistenciasPacientesRehab.as_view(), name="resumen_asistencias_rehab"),
    path(route='pacientes/asistencias_list/',view=AsistenciasPacientesRehabList.as_view(), name='asistencias_rehab_list'),
]

profesionales = [
    path('profesionales/delete/<int:id>', ProfesionalRehabDelete.as_view(), name='profesional_rehab_delete'),
    path(route='profesionales/list',view=ProfesionalRehabList.as_view(), name='profesional_rehab_list'),
    path(route='profesionales/horas_teoricas',view=HorasTeoricasProfesionalRehabList.as_view(), name='profesional_rehab_horas_teoricas_list'),
    path(route='profesionales/detail/<int:id>',view=ProfesionalRehabDetail.as_view(), name='profesional_rehab_detail'),
    path(route='profesionales/create',view=ProfesionalRehabCreate.as_view(), name='profesional_rehab_create'),
    path(route='profesional/create_from_existent',view=ProfesionalRehabCreateFromExistent.as_view(), name='profesional_rehab_create_from_existent'),
    path(route='profesional/update/<int:id>',view=ProfesionalRehabUpdate.as_view(), name='profesional_rehab_update'),
]

tratamiento_profesional = [
    path(route='tratamiento_profesional/list/<int:id>',view=TratamientoProfesionaRehablList.as_view(), name='tratamiento_profesional_rehab_list'),
    path(route='tratamiento_profesional/create/<int:id>',view=TratamientoProfesionalRehabCreate.as_view(), name='tratamiento_profesional_rehab_create'),
    path(route='tratamiento_profesional/delete/<int:id>',view=TratamientoProfesionalRehabDelete.as_view(), name='tratamiento_profesional_rehab_delete'),
    #path(route='tratamientos/<int:profesional_id>/',view=TratamientosPorProfesionalView.as_view(), name='tratamientos_por_profesional'),
]

rehabilitacion = [
    path(route='rehabilitacion/create/<int:id>',view=RehabilitacionCreate.as_view(), name='rehab_create'),
    path(route='rehabilitacion/update/<int:id>',view=RehabilitacionUpdate.as_view(), name='rehab_update'),
]

alta = [
    path(route='alta/create/<int:id>',view=AltaCreate.as_view(), name='alta_create'),
    path(route="diagnosticos_etiologicos/<int:tipo_discapacidad_id>/", view=DiagnosticoEtiologicoByTipoDiscapacidadView.as_view(), name="get_diagnosticos_etiologicos_by_tipo_discapacidad"),
    path(route='alta/detail/<int:id>',view=AltaDetail.as_view(), name='alta_detail'),
    path(route='alta/terminate/<int:id>',view=AltaTerminate.as_view(), name='alta_terminate'),
    path(route='alta_tipo_discapacidad/create/<int:alta_id>',view=AltaTipoDiscapacidadCreate.as_view(), name='alta_tipo_discapacidad_create'),
    path(route='alta_tipo_discapacidad/list/<int:alta_id>',view=AltaTipoDiscapacidadList.as_view(), name='alta_tipo_discapacidad_list'),
    path(route='alta_tipo_discapacidad/update/<int:alta_tipo_discapacidad_id>',view=AltaTipoDiscapacidadUpdate.as_view(), name='alta_tipo_discapacidad_update'),
    path(route='alta_tipo_discapacidad/remove/<int:alta_tipo_discapacidad_id>',view=AltaTipoDiscapacidadRemove.as_view(), name='alta_tipo_discapacidad_remove'),
    path(route='alta_etiologico/create/<int:alta_id>',view=AltaEtiologicoCreate.as_view(), name='alta_etiologico_create'),
    path(route='alta_etiologico/list/<int:alta_id>',view=AltaEtiologicoList.as_view(), name='alta_etiologico_list'),
    path(route='alta_etiologico/update/<int:alta_etiologico_id>',view=AltaEtiologicoUpdate.as_view(), name='alta_etiologico_update'),
    path(route='alta_etiologico/remove/<int:alta_etiologico_id>',view=AltaEtiologicoRemove.as_view(), name='alta_etiologico_remove'),
    path(route='alta_funcional/create/<int:alta_id>',view=AltaFuncionalCreate.as_view(), name='alta_funcional_create'),
    path(route='alta_funcional/list/<int:alta_id>',view=AltaFuncionalList.as_view(), name='alta_funcional_list'),
    path(route='alta_funcional/update/<int:alta_funcional_id>',view=AltaFuncionalUpdate.as_view(), name='alta_funcional_update'),
    path(route='alta_funcional/remove/<int:alta_funcional_id>',view=AltaFuncionalRemove.as_view(), name='alta_funcional_remove'),
]

tipos_discapacidad = [
    path(route='diagnosticos/tipo_discapacidad/list',view=TipoDiscapacidadList.as_view(), name='tipo_discapacidad_list'),
    path(route='diagnosticos/tipo_discapacidad/create',view=TipoDiscapacidadCreate.as_view(), name='tipo_discapacidad_create'),
    path(route='diagnosticos/tipo_discapacidad/update/<int:id>',view=TipoDiscapacidadUpdate.as_view(), name='tipo_discapacidad_update'),
    path(route='diagnosticos/tipo_discapacidad/delete/<int:id>',view=TipoDiscapacidadDelete.as_view(), name='tipo_discapacidad_delete'),
]

diagnosticos_etiologicos = [
    path(route='diagnosticos/diagnosticos_etiologicos/list',view=DiagnosticosEtiologicosList.as_view(), name='diagnosticos_etiologicos_list'),
    path(route='diagnosticos/diagnosticos_etiologicos/create',view=DiagnosticoEtiologicoCreate.as_view(), name='diagnosticos_etiologicos_create'),
    path(route='diagnosticos/diagnosticos_etiologicos/update/<int:id>',view=DiagnosticoEtiologicoUpdate.as_view(), name='diagnosticos_etiologicos_update'),
    path(route='diagnosticos/diagnosticos_etiologicos/delete/<int:id>',view=DiagnosticoEtiologicoDelete.as_view(), name='diagnosticos_etiologicos_delete'),
]

diagnosticos_funcionales = [
    path(route='diagnosticos/diagnosticos_funcionales/list',view=DiagnosticoFuncionalList.as_view(), name='diagnosticos_funcionales_list'),
    path(route='diagnosticos/diagnosticos_funcionales/create',view=DiagnosticoFuncionalCreate.as_view(), name='diagnosticos_funcionales_create'),
    path(route='diagnosticos/diagnosticos_funcionales/update/<int:id>',view=DiagnosticoFuncionalUpdate.as_view(), name='diagnosticos_funcionales_update'),
    path(route='diagnosticos/diagnosticos_funcionales/delete/<int:id>',view=DiagnosticoFuncionalDelete.as_view(), name='diagnosticos_funcionales_delete'),
]

agenda = [
    path(route='agenda_rehab/list',view=AgendaRehabList.as_view(), name='agenda_rehab_list'),
    path(route='agenda_profesional_rehab/<int:id>',view=AgendaProfesionalRehab.as_view(), name='agenda_profesional_rehab'),
    path(route='agenda_paciente_rehab/<int:id>',view=AgendaPacienteRehab.as_view(), name='agenda_paciente_rehab'),
    path(route='agenda_paciente_rehab_detail/<int:id>',view=AgendaPacienteRehabDetail.as_view(), name='agenda_paciente_rehab_detail'),
    path(route='agenda_paciente_rehab_to_pdf/<int:id>',view=AgendaPacienteRehabToPDF.as_view(), name='agenda_paciente_rehab_to_pdf'),
    path(route='agenda_profesional_rehab_to_pdf/<int:id>',view=AgendaProfesionalRehabToPDF.as_view(), name='agenda_profesional_rehab_to_pdf'),
    path(route='agenda_paciente_rehab_create/<int:id>',view=AgendaPacienteRehabCreate.as_view(), name='agenda_paciente_rehab_create'),
    path(route='agenda_paciente_rehab_update/<int:id>',view=AgendaPacienteRehabUpdate.as_view(), name='agenda_paciente_rehab_update'),
    path(route='agenda_paciente_rehab_delete/<int:id>',view=AgendaRehabDelete.as_view(), name='agenda_paciente_rehab_delete'),
    path(route='disponibilidad_profesional_rehab/<int:id>',view=DisponibilidadProfesionalRehabList.as_view(), name='disponibilidad_profesional_rehab'),
    path(route='disponibilidad_profesional_rehab/update/<int:id>',view=DisponibilidadProfesionalRehabUpdate.as_view(), name='disponibilidad_profesional_rehab_update'),
    path(route='disponibilidad_profesional_rehab/delete/<int:id>',view=DisponibilidadProfesionalRehabDelete.as_view(), name='disponibilidad_profesional_rehab_delete'),
]

turnos = [
    path(route='turnos/', view=TurnoList.as_view(), name='turnos_rehab'),
    path(route='turnos/create/', view=TurnoCreate.as_view(), name='turno_rehab_create'),
    path(route='turnos/update/<int:id>/', view=TurnoUpdate.as_view(), name='turno_rehab_update'),
    path(route='turnos/detail/<int:id>/', view=TurnoDetail.as_view(), name='turno_rehab_detail'),
    path(route='turnos/update_estado/<int:id>/', view=TurnoEstadoUpdate.as_view(), name='turno_rehab_update_estado'),
    path(route='turnos/paciente/<int:id>/', view=TurnoPacienteDetailRedirect.as_view(), name='turno_paciente_detail'),
    path(route='turnos/tratamientos/<int:profesional_id>/', view=TratamientosPorProfesionalRehabView.as_view(), name='turnos_tratamientos_por_profesional'),
    path(route='turnos/delete/<int:id>/', view=TurnoDelete.as_view(), name='turno_rehab_delete'),
    path(route='turnos/profesional/to_pdf/', view=TurnosProfesionalRehabToPDF.as_view(), name='profesional_turnos_to_pdf'),
    path(route='turnos/profesional/unico/to_pdf/', view=TurnoUnicoProfesionalRehabToPDF.as_view(), name='profesional_turno_unico_to_pdf'),
]

asistencia = [
    path(route='check_in_rehab/',view=CheckInRehab.as_view(), name='check_in_rehab'),
    path(route='check_in_rehab_error_dni/',view=CheckInRehabErrorDni.as_view(), name='check_in_error_dni'),
    path(route='check_in_error_agenda_activa/',view=CheckInRehabErrorAgendaActiva.as_view(), name='check_in_error_agenda_activa'),
    path(route='check_in_error_asistencia_registrada/',view=CheckInRehabErrorAsistenciaRegistrada.as_view(), name='check_in_error_asistencia_registrada'),
    path(route='check_in_error_dia_incorrecto/<int:id>',view=CheckInRehabErrorDiaIncorrecto.as_view(), name='check_in_error_dia_incorrecto'),
    path(route='check_in_rehab_manual/<int:id>/<str:fecha>/',view=CheckInRehabManual.as_view(), name='check_in_rehab_manual'),
    path(route='check_in_rehab_agenda_manual/<int:id>/',view=CheckInRehabAgendaManual.as_view(), name='check_in_rehab_agenda_manual'),
    path(route='check_in_error_asistencia_registrada_manual/',view=CheckInRehabErrorAsistenciaRegistradaManual.as_view(), name='check_in_error_asistencia_registrada_manual'),
]

informes = [
    path(route='informes/<int:id>',view=InformesList.as_view(), name='informes'),
    path(route='informe_create/<int:id>',view=InformeCreate.as_view(), name='informe_create'),
    path(route='informe_update/<int:id>',view=InformeUpdate.as_view(), name='informe_update'),
    path(route='informe_detail/<int:id>',view=InformeDetail.as_view(), name='informe_detail'),
    path(route='informe_delete/<int:id>',view=InformeDelete.as_view(), name='informe_delete'),
    path(route='archivo_create/<int:id>',view=ArchivoCreate.as_view(), name='archivo_create'),
    path(route='archivo_delete/<int:id_archivo>/<int:id_informe>',view=ArchivoDelete.as_view(), name='archivo_delete'),
    path(route='link_create/<int:id>',view=LinkCreate.as_view(), name='link_create'),
    path(route='link_delete/<int:id_link>/<int:id_informe>',view=LinkDelete.as_view(), name='link_delete'),
]

pacientes_fisiatria = [
    path(route='pacientes/fisiatria/list/<state>',view=PacientesFisiatriaList.as_view(), name='pacientes_fisiatria_list'),
    path(route='pacientes/fisiatria/detail/<int:id>',view=PacienteFisiatriaDetail.as_view(), name='paciente_fisiatria_detail'),
    path(route='pacientes/fisiatria/create',view=PacienteFisiatriaCreate.as_view(), name='paciente_fisiatria_create'),
    path(route='pacientes/fisiatria/delete/<int:id>',view=PacienteFisiatriaDelete.as_view(), name='paciente_fisiatria_delete'),
    path(route='pacientes/fisiatria/update/<int:id>',view=PacienteFisiatriaUpdate.as_view(), name='paciente_fisiatria_update'),
    path(route='pacientes/fisiatria/create_from_existent',view=PacienteFisiatriaCreateFromExistent.as_view(), name='paciente_fisiatria_create_from_existent'),
    path(route='pacientes/fisiatria/redirect_from_existent',view=PacienteFisiatriaRedirectFromExistent.as_view(), name='paciente_fisiatria_redirect_from_existent'),
]

urlpatterns = (
    inicio + 
    pacientes + 
    profesionales + 
    rehabilitacion + 
    alta + tipos_discapacidad + 
    diagnosticos_etiologicos + 
    diagnosticos_funcionales + 
    tratamiento_profesional + 
    agenda + 
    turnos +
    asistencia + 
    informes +
    pacientes_fisiatria
    )
