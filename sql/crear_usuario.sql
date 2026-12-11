-- Usuario para que Pentaho se conecte a la base de datos (solo en local).
-- Ejecutar UNA vez, después de modelo_fisico.sql:   sudo mysql < crear_usuario.sql
CREATE USER IF NOT EXISTS 'apd'@'localhost' IDENTIFIED BY 'apd2026';
GRANT ALL PRIVILEGES ON almacen_inundaciones.* TO 'apd'@'localhost';
FLUSH PRIVILEGES;
