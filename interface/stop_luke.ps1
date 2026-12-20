# Stops LUKE: his server (:8750) and the model server (:8080). Nothing else on the machine is touched.
# luke_ctl.py finds them by port and stops only a python (8750) or llama-server (8080) found there, as this script
# always did; the session host (:8751) is left running so sessions carry on.
& "$PSScriptRoot\server-venv\Scripts\python.exe" "$PSScriptRoot\luke_ctl.py" stop
