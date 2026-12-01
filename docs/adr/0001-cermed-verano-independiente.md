# CERMED Verano mantiene datos independientes

En la entrevista de alcance se decidió que CERMED Verano tendrá una base de datos propia en el mismo servidor y no sincronizará cambios con CERMED. La carga inicial incluirá todos los pacientes de rehabilitación, incluidos los inactivos, y los profesionales del área. También se copiarán diagnósticos y tratamientos asignados. De la selección adicional se copiarán únicamente agendas y disponibilidades de profesionales. Se excluyen asistencias históricas e informes completos, incluidos sus textos, datos, adjuntos y enlaces. La funcionalidad de informes seguirá disponible para crear informes propios de Verano. El sistema seguirá habilitado después de la temporada.

Esta separación permite operar Verano de forma independiente: las modificaciones posteriores en cualquiera de los sistemas no se reflejarán en el otro. El destino solicitado es `verano.cermed.com.ar`. Se mantendrá una misma base de código para ambos sistemas. La base paralela será `cermed_verano`, con usuario exclusivo, dentro del servicio MySQL del servidor. Ambos sistemas compartirán las interrupciones de ese servicio. El usuario confirmó el alcance final y autorizó avanzar con la implementación.

Se excluye Fisiatría. Se incluyen las funcionalidades de pacientes de rehabilitación, gestión de profesionales y CheckInRehab. Los usuarios iniciales serán los de rehabilitación, profesionales e ingreso de rehabilitación, más administradores, conservando sus contraseñas y permisos actuales. La identidad visual acordada utiliza turquesa y coral y el nombre visible CERMED Verano, también en ingreso y CheckIn.

Los módulos excluidos, incluidos Finanzas, Administración general y Fisiatría, se bloquearán también por URL directa. Se habilitarán las funciones auxiliares necesarias para rehabilitación, como obras sociales y prestaciones. Los permisos copiados no habilitarán módulos fuera de este alcance.

En una aclaración posterior, el usuario pidió disponer de Django Admin en Verano.
Se habilita `/admin/` para usuarios y grupos y los modelos incluidos en Verano,
respetando los permisos staff habituales. Los modelos fuera de alcance quedan
ocultos y bloqueados también por URL directa, incluso para superusuarios. El
admin de la instancia principal mantiene su comportamiento anterior.
