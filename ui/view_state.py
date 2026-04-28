from dataclasses import dataclass

from domain.types import FeedbackLevel, MachineState


@dataclass(frozen=True)
class ViewState:
    power_on: bool

    status_text: str
    info_text: str
    action_text: str

    banner_text: str
    banner_visible: bool
    banner_level: str

    rpm_text: str
    rpm_calc_led_on: bool

    param_title: str
    param_text: str
    param_calc_led_on: bool

    angle_text: str

    ready_led_on: bool
    run_led_on: bool
    estop_led_on: bool

    edit_rpm_led_on: bool
    edit_d_led_on: bool
    edit_v_led_on: bool

    cw_led_on: bool
    ccw_led_on: bool

    direction_button_enabled: bool
    heel_button_enabled: bool
    heel_button_checked: bool

    estop_button_enabled: bool
    estop_latched: bool

    pedal_percent_text: str


def build_view_state(model) -> ViewState:
    param_title, param_value, param_is_calculated = model.display2_title_and_value()
    sign = "+" if model.direction == 1 else "-"
    banner = model.active_banner()

    return ViewState(
        power_on=model.power_on,

        status_text=model.status_text(),
        info_text=model.info_text(),
        action_text=model.action_feedback_text,

        banner_text=banner.text,
        banner_visible=bool(banner.text),
        banner_level=banner.level.value,

        rpm_text=f"{model.rpm_display_value():0.1f}",
        rpm_calc_led_on=model.rpm_is_calculated(),

        param_title=param_title,
        param_text=f"{param_value:0.1f}",
        param_calc_led_on=param_is_calculated,

        angle_text=f"{sign}{model.angle_actual_value():0.1f}°",

        ready_led_on=model.state == MachineState.READY,
        run_led_on=model.state == MachineState.RUN,
        estop_led_on=model.state == MachineState.ESTOP or model.state == MachineState.FAULT,

        edit_rpm_led_on=model.focus.value == "RPM",
        edit_d_led_on=model.focus.value == "DIAM",
        edit_v_led_on=model.focus.value == "TS",

        cw_led_on=model.direction == 1,
        ccw_led_on=model.direction == -1,

        direction_button_enabled=model.can_change_direction() and model.state != MachineState.ESTOP,
        heel_button_enabled=model.power_on and not model.estop_latched and model.state != MachineState.FAULT,
        heel_button_checked=model.heel_latch,

        estop_button_enabled=model.power_on,
        estop_latched=model.estop_latched,

        pedal_percent_text=f"{int(model.pedal * 100)}%",
    )