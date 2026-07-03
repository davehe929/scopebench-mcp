# USB DHO804D Example Flow

This flow assumes a RIGOL DHO804D connected through the rear USB DEVICE port and
a working Windows VISA runtime.

Verified device used during development:

```text
RIGOL TECHNOLOGIES,DHO804D,YOUR_SCOPE_SERIAL,00.01.05
USB0::0x1AB1::0x044D::YOUR_SCOPE_SERIAL::INSTR
```

## 1. Confirm The Instrument

Compatibility CLI:

```powershell
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py list
python src\scopebench_mcp\drivers\rigol_dho804d_visa.py --serial YOUR_SCOPE_SERIAL idn
```

MCP handlers from a local Python shell:

```powershell
$env:PYTHONPATH='src'
python -c "from scopebench_mcp.tool_handlers import scope_list; print(scope_list())"
python -c "from scopebench_mcp.tool_handlers import scope_identify; print(scope_identify(serial='YOUR_SCOPE_SERIAL'))"
```

## 2. Read Status

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_status; print(scope_status(channel=1, serial='YOUR_SCOPE_SERIAL'))"
```

## 3. Configure Conservatively

For DHO804D firmware `00.01.05`, set probe ratio before channel scale. The
current driver does this internally for `scope_configure_channel`.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_configure_channel; print(scope_configure_channel(channel=1, enabled=True, coupling='DC', probe_ratio=10, scale_v_per_div=0.1, offset_v=0, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_timebase; print(scope_configure_timebase(scale_s_per_div=0.001, offset_s=0, serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_trigger; print(scope_configure_trigger(source_channel=1, level_v=0.14, slope='positive', serial='YOUR_SCOPE_SERIAL'))"
python -c "from scopebench_mcp.tool_handlers import scope_configure_acquisition; print(scope_configure_acquisition(acquisition_type='normal', memory_depth='AUTO', serial='YOUR_SCOPE_SERIAL'))"
```

## 4. Read Instrument-Side Measurements

Use this when you need concise numerical evidence without reading waveform CSV
data.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_measure; print(scope_measure(channel=1, measurements=['frequency', 'vpp', 'mean', 'rms', 'duty'], serial='YOUR_SCOPE_SERIAL'))"
```

Invalid or unavailable measurements are returned with `valid: False`.

## 5. Optional Autoscale Starting Point

Only run autoscale after the human operator confirms the physical probing and
signal are safe for autoscale. The returned status is a starting point, not a
final configuration.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_autoscale; print(scope_autoscale(channel=1, confirm_physical_setup=True, wait_s=5, serial='YOUR_SCOPE_SERIAL'))"
```

## 6. Control Acquisition State

Use this when you need an explicit RUN or STOP state.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_control; print(scope_control(action='run', channel=1, wait_s=1, serial='YOUR_SCOPE_SERIAL')); print(scope_control(action='stop', channel=1, wait_s=1, serial='YOUR_SCOPE_SERIAL'))"
```

## 7. Capture One Triggered Event

Use this when one event must be armed, awaited, and saved as evidence. This
example explicitly restores continuous acquisition after the capture.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_capture_single; print(scope_capture_single(channel=1, points=1000, trigger_timeout_s=10, run_after_capture=True, captures_dir='captures', capture_name='example_single_ch1', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

On timeout, the tool sends STOP, writes no waveform files, and leaves the scope
stopped for inspection.

## 8. Capture A Screen Image

Use this when you only need visual state.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_screenshot; print(scope_screenshot(captures_dir='captures', capture_name='example_screen_only', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Expected files:

```text
captures\example_screen_only\metadata.json
captures\example_screen_only\screen.png
```

## 9. Capture Screen Waveform Evidence

Use this when you need data and summary statistics.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_acquire_screen; print(scope_acquire_screen(channel=1, points=1000, captures_dir='captures', capture_name='example_ch1', serial='YOUR_SCOPE_SERIAL', screenshot_method='display_png'))"
```

Expected files:

```text
captures\example_ch1\metadata.json
captures\example_ch1\waveform.csv
captures\example_ch1\preview.png
captures\example_ch1\screen.png
```

## 10. Optional Stopped Memory Capture

Use this only when screen waveform evidence is too coarse and stopping
acquisition is acceptable.

```powershell
python -c "from scopebench_mcp.tool_handlers import scope_acquire_memory; print(scope_acquire_memory(channel=1, points=10000, captures_dir='captures', capture_name='example_memory_ch1', stop_before_capture=True, serial='YOUR_SCOPE_SERIAL'))"
```

Expected files:

```text
captures\example_memory_ch1\metadata.json
captures\example_memory_ch1\waveform.csv
captures\example_memory_ch1\preview.png
```

## Safety Boundary

These commands control the oscilloscope. They do not verify probe grounding,
isolation, voltage limits, or whether the circuit is safe to measure. The human
operator remains responsible for physical measurement safety.
