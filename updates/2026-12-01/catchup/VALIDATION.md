# Validation · December 1, 2026

Eleven offline behavioral tests passed under Python 3.12 with fastavro 1.13.1, Astropy 8.0.3 and PyYAML 6.0.4. Shell syntax checks passed for the installer and launcher.

A separate integration check copied the reviewed distant-watch 0.2.3 program and its existing rw_core/live_avro modules into a temporary test installation, exported one selected synthetic detection as Avro, and invoked the real backend through the new launcher function. It inserted the exact source ID into a separate SQLite database and generated HTML/JSON with archive-selection provenance. This checks compatibility and reporting, not scientific discovery performance.

No live archive request was submitted and no Kafka download was performed here. The first run on Pots must verify its existing credentials, installed fink-client command, portal configuration acceptance, availability of the requested archive night, transfer completion and current installed science backend. Test success does not imply last night's full archive has been retrieved.
