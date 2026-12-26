-- Reference data. Sites, areas and observations are loaded from data/
-- by scripts/load_postgis.py (or COPY; see README).

INSERT INTO regions (name) VALUES
    ('Milan urban'), ('Po plain west'), ('Po plain east'),
    ('Pre-Alps'), ('Alps'), ('Oltrepo Pavese')
ON CONFLICT (name) DO NOTHING;

INSERT INTO data_sources (name, description, licence, is_synthetic) VALUES
    ('synthetic-generator-v1',
     'Seeded simulation in src/generate_data.py; fictional sites and values',
     'MIT (this repository)', true)
ON CONFLICT (name) DO NOTHING;

INSERT INTO indicators (indicator_code, name, unit, threshold, direction) VALUES
    ('pm25',         'PM2.5 monthly mean',    'ug/m3', 25,   'above'),
    ('no2',          'NO2 monthly mean',      'ug/m3', 40,   'above'),
    ('ndvi',         'NDVI monthly median',   'index', 0.35, 'below'),
    ('temp_anomaly', 'Temperature anomaly',   'degC',  2.0,  'above'),
    ('nitrate',      'River nitrate',         'mg/L',  25,   'above')
ON CONFLICT (indicator_code) DO NOTHING;
