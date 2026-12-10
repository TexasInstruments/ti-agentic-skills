# MSP DriverLib to Zephyr

How a bare-metal MSPM0/MSPM33 driverlib project maps to Zephyr. In driverlib, SysConfig generates
`ti_msp_dl_config.c/.h` and the app calls `DL_*` functions on peripheral registers. In Zephyr,
the devicetree describes the hardware, a Zephyr driver owns the peripheral, and the app calls the
generic API on a `struct device`. The Zephyr drivers program the registers themselves (some use
driverlib, most use the registers directly); the app does not call `DL_*` for a peripheral a
driver owns.

## Project structure

| driverlib project | Zephyr app |
|---|---|
| `.syscfg` + generated `ti_msp_dl_config.c/.h` | devicetree overlay (`boards/<board>.overlay`) + `prj.conf` |
| `SYSCFG_DL_init()` in `main()` | nothing: drivers init themselves before `main()` (`SYS_INIT`, `DEVICE_DT_DEFINE`) |
| `GPIO_LEDS_USER_LED_1_PIN` macros from SysConfig | `GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios)` |
| `I2C_INST`, `UART_0_INST` | `DEVICE_DT_GET(DT_NODELABEL(i2c1))`, `DEVICE_DT_GET(DT_NODELABEL(unicomm1_0_uart))` |
| CCS / makefile project | `CMakeLists.txt` + `west build` (skill `ti-zephyr-new-app` if installed) |
| a `while (1)` super-loop with `__WFI()` | threads, `k_sleep()`, work queues; the idle thread sleeps the core |

## Calls

| driverlib | Zephyr | Header |
|---|---|---|
| `DL_GPIO_initDigitalOutput`, `DL_GPIO_enableOutput` | `gpio_pin_configure_dt(&spec, GPIO_OUTPUT_INACTIVE)` | `zephyr/drivers/gpio.h` |
| `DL_GPIO_setPins` / `clearPins` / `togglePins` | `gpio_pin_set_dt(&spec, 1)` / `(&spec, 0)` / `gpio_pin_toggle_dt(&spec)` | same |
| `DL_GPIO_readPins` | `gpio_pin_get_dt(&spec)` | same |
| GPIO interrupt: `DL_GPIO_enableInterrupt` + `GPIOA_IRQHandler` | `gpio_pin_interrupt_configure_dt(&spec, GPIO_INT_EDGE_TO_ACTIVE)` + `gpio_add_callback()` | same |
| `DL_UART_transmitData(Blocking)` | `uart_poll_out(dev, c)` | `zephyr/drivers/uart.h` |
| `DL_UART_receiveData(Blocking)` | `uart_poll_in(dev, &c)` (0 when a byte was read) | same |
| UART interrupts: `DL_UART_enableInterrupt` + `UART0_IRQHandler` | `uart_irq_callback_user_data_set()`, `uart_irq_rx_enable()`, in the callback `uart_irq_update()`, `uart_fifo_read()` | same |
| printf to the console UART | `printk()` / `printf()`; the console is `zephyr,console` in `chosen` | `zephyr/sys/printk.h` |
| I2C controller: `DL_I2C_fillControllerTXFIFO` + `startControllerTransfer` + status polling | `i2c_write_dt()`, `i2c_read_dt()`, `i2c_write_read_dt()`, `i2c_burst_read_dt()` on an `i2c_dt_spec` | `zephyr/drivers/i2c.h` |
| I2C target (`DL_I2CT_*`) | `i2c_target_register()` with callbacks | same |
| SPI: `DL_SPI_transmitData8` + receive polling | `spi_transceive_dt()` with `spi_buf_set` | `zephyr/drivers/spi.h` |
| `DL_TimerG_startCounter` + `TIMG0_IRQHandler` (periodic tick) | `k_timer_start()` with a callback, or `counter_set_top_value()` for a hardware timer | `zephyr/kernel.h`, `zephyr/drivers/counter.h` |
| PWM via `DL_TimerG_setCaptureCompareValue` | `pwm_set_dt(&spec, period, pulse)` | `zephyr/drivers/pwm.h` |
| ADC: `DL_ADC12_startConversion` + `getMemResult` | `adc_channel_setup_dt()`, `adc_read_dt()` (`io-channels` in the devicetree) | `zephyr/drivers/adc.h` |
| `DL_WWDT_restart` | `wdt_install_timeout()`, `wdt_setup()`, `wdt_feed()` | `zephyr/drivers/watchdog.h` |
| `delay_cycles(n)` | `k_busy_wait(us)` (busy) or `k_sleep(K_MSEC(ms))` (lets other threads run) | `zephyr/kernel.h` |
| `NVIC_EnableIRQ(X_INT_IRQn)` + `X_IRQHandler` | the driver connects its IRQ; for a raw IRQ: `IRQ_CONNECT()` + `irq_enable()` | `zephyr/irq.h` |
| `__disable_irq()` / `__enable_irq()` | `irq_lock()` / `irq_unlock(key)`, or a `k_spinlock` | `zephyr/irq.h` |
| `__WFI()` in the main loop | `k_sleep(K_FOREVER)` or wait on a semaphore; power states via `CONFIG_PM` | `zephyr/kernel.h` |
| flags set in an IRQ handler, polled in `main` | `k_sem_give()` in the callback, `k_sem_take()` in a thread | same |
| `DL_SYSCTL_*` clock setup | board devicetree clock nodes (`&hfxt`, `&syspll`, `&sysosc`); not in app code | |

## Pin names

| SysConfig | Zephyr devicetree |
|---|---|
| MSPM0 `UART0`, `I2C1`, `SPI0` | node labels `uart0`, `i2c1`, `spi0`; pin groups `uart0_tx_pa10`, `i2c1_sda_pa16` |
| MSPM33 `UC1_0`, `UC12` (unicomm) | parent `unicomm1_0` / `unicomm12` plus the function node `<parent>_uart`, `_i2c`, `_spi`; pin groups `uc1_0_tx_pa10`, `uc12_rx_pa11` |
| `PB22` on a GPIO module | `<&gpiob 22 GPIO_ACTIVE_HIGH>` |

## Not one-to-one

- DMA: Zephyr drivers use DMA on their own when configured; app-level `DL_DMA_*` becomes
  `zephyr/drivers/dma.h` only for memory-to-memory or custom transfers.
- Register-level code with no Zephyr API (special timer modes, MATHACL):
  - MSPM0: driverlib is in the build (`modules/hal/ti/mspm0/source/ti/driverlib`), so
    `#include <ti/driverlib/dl_gpio.h>` and calling `DL_*` works. Use it only for peripherals no
    Zephyr driver owns (the node stays `disabled`).
  - MSPM33 and AM13: the MSP driverlib is not on the include path; their Zephyr drivers do not
    use it. Use the Zephyr API, or the CMSIS device registers. Porting driverlib for them is
    not supported.
- NONMAIN (boot configuration) and BSL settings: not set from Zephyr.
