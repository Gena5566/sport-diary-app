from datetime import datetime, timedelta
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import (
    Workout,
    DataSource,
    AthleteProfile,
    AthleteObservation,
    SleepSession,
    HealthMeasurement,
    DailyHealthSummary,
)
from app.utils.athlete import calculate_age


def seconds_to_minutes(value):
    if value is None:
        return None
    return round(value / 60, 2)


class ContextAssembler:
    def __init__(self, db: Session):
        self.db = db

    def assemble_context(self, owner_id: int) -> dict:
        # 1. Профиль спортсмена
        profile = (
            self.db.query(AthleteProfile)
            .filter(AthleteProfile.owner_id == owner_id)
            .first()
        )

        profile_data = (
            {
                "date_of_birth": (
                    profile.date_of_birth.isoformat()
                    if profile.date_of_birth
                    else None
                ),
                "age": calculate_age(profile.date_of_birth),
                "age_group": profile.age_group,
                "sex": profile.sex,
                "height_cm": profile.height_cm,
                "weight_kg": profile.weight_kg,
                "sports_experience": profile.sports_experience,
                "training_goals": profile.training_goals,
                "preferences": profile.preferences,
                "schedule_constraints": profile.schedule_constraints,
                "performance_metrics": profile.performance_metrics,
                "recovery_profile": profile.recovery_profile,
            }
            if profile
            else {}
        )

        # 2. Последние наблюдения спортсмена
        observations = (
            self.db.query(AthleteObservation)
            .filter(AthleteObservation.owner_id == owner_id)
            .order_by(desc(AthleteObservation.created_at))
            .limit(5)
            .all()
        )

        observations_data = [
            {
                "date": (
                    observation.created_at.isoformat()
                    if observation.created_at
                    else None
                ),
                "observation": observation.observation_text,
                "source_type": observation.source_type,
                "confidence_score": observation.confidence_score,
            }
            for observation in observations
        ]

        # 3. Последние тренировки
        workouts = (
            self.db.query(Workout)
            .filter(Workout.owner_id == owner_id)
            .order_by(desc(Workout.started_at))
            .limit(5)
            .all()
        )

        workouts_data = []

        for workout in workouts:
            segments_data = []
            garmin_sets_data = [
                {
                    "message_index": item.message_index,
                    "set_type": item.set_type,
                    "start_time": (
                        item.start_time.isoformat()
                        if item.start_time
                        else None
                    ),
                    "duration_seconds": item.duration_seconds,
                    "repetition_count": item.repetition_count,
                    "weight": item.weight,
                    "weight_unit": item.weight_unit,
                    "exercise_name": item.exercise_name,
                    "exercise_category": item.exercise_category,
                    "recognition_probability": item.recognition_probability,
                }
                for item in workout.garmin_sets
            ]
            active_sets = [
                item for item in garmin_sets_data
                if item["set_type"] == "ACTIVE"
            ]
            rest_periods = [
                item for item in garmin_sets_data
                if item["set_type"] == "REST"
            ]
            active_durations = [
                item["duration_seconds"]
                for item in active_sets
                if item["duration_seconds"] is not None
            ]

            for segment in workout.segments:
                exercises_data = []

                for exercise in segment.exercises:
                    sets_data = [
                        {
                            "set_number": exercise_set.set_number,
                            "round_number": exercise_set.round_number,
                            "circuit_number": exercise_set.circuit_number,
                            "repetitions": exercise_set.repetitions,
                            "weight_kg": (
                                float(exercise_set.weight_kg)
                                if exercise_set.weight_kg is not None
                                else None
                            ),
                            "duration_seconds": exercise_set.duration_seconds,
                            "distance_meters": exercise_set.distance_meters,
                            "rest_seconds": exercise_set.rest_seconds,
                            "perceived_exertion": (
                                exercise_set.perceived_exertion
                            ),
                            "notes": exercise_set.notes,
                        }
                        for exercise_set in exercise.sets
                    ]

                    exercises_data.append(
                        {
                            "exercise_name": exercise.exercise_name,
                            "notes": exercise.notes,
                            "sets": sets_data,
                        }
                    )

                segments_data.append(
                    {
                        "discipline_id": segment.discipline_id,
                        "segment_type": (
                            segment.segment_type.value
                            if hasattr(segment.segment_type, "value")
                            else str(segment.segment_type)
                        ),
                        "name": segment.name,
                        "order_index": segment.order_index,
                        "duration_minutes": seconds_to_minutes(
                            segment.duration_seconds
                        ),
                        "rest_seconds": segment.rest_seconds,
                        "repetition_type": (
                            segment.repetition_type.value
                            if hasattr(segment.repetition_type, "value")
                            else str(segment.repetition_type)
                            if segment.repetition_type is not None
                            else None
                        ),
                        "planned_count": segment.planned_count,
                        "item_duration_seconds": segment.item_duration_seconds,
                        "activity_mode": segment.activity_mode,
                        "notes": segment.notes,
                        "groups": [
                            {
                                "group_type": (
                                    group.group_type.value
                                    if hasattr(group.group_type, "value")
                                    else str(group.group_type)
                                ),
                                "name": group.name,
                                "rounds_count": group.rounds_count,
                                "rest_seconds": group.rest_seconds,
                                "order_index": group.order_index,
                            }
                            for group in segment.groups
                        ],
                        "exercises": exercises_data,
                    }
                )

            workouts_data.append(
                {
                    "id": workout.id,
                    "activity_id": workout.external_id,
                    "source": workout.source.code if workout.source else None,
                    "title": workout.title,
                    "description": workout.description,
                    "training_type": workout.training_type,
                    "status": workout.status,
                    "started_at": (
                        workout.started_at.isoformat()
                        if workout.started_at
                        else None
                    ),
                    "ended_at": (
                        workout.ended_at.isoformat()
                        if workout.ended_at
                        else None
                    ),
                    "duration_minutes": seconds_to_minutes(
                        workout.duration_seconds
                    ),
                    "distance_meters": workout.distance_meters,
                    "calories": workout.calories,
                    "avg_heart_rate": workout.avg_heart_rate,
                    "max_heart_rate": workout.max_heart_rate,
                    "avg_speed": workout.avg_speed,
                    "max_speed": workout.max_speed,
                    "avg_pace_seconds_per_km": (
                        workout.avg_pace_seconds_per_km
                    ),
                    "elevation_gain_meters": workout.elevation_gain_meters,
                    "elevation_loss_meters": workout.elevation_loss_meters,
                    "perceived_exertion": workout.perceived_exertion,
                    "intensity": workout.intensity,
                    "notes": workout.notes,
                    "segments": segments_data,
                    "garmin_details": self._garmin_details_context(workout),
                    "garmin_strength_summary": (
                        {
                            "active_set_count": len(active_sets),
                            "total_repetitions": sum(
                                item["repetition_count"] or 0
                                for item in active_sets
                            ),
                            "active_time_seconds": round(
                                sum(active_durations), 2
                            ),
                            "rest_period_count": len(rest_periods),
                            "rest_time_seconds": round(
                                sum(
                                    item["duration_seconds"] or 0
                                    for item in rest_periods
                                ),
                                2,
                            ),
                            "average_active_set_seconds": (
                                round(
                                    sum(active_durations)
                                    / len(active_durations),
                                    2,
                                )
                                if active_durations
                                else None
                            ),
                        }
                        if garmin_sets_data
                        else None
                    ),
                    "garmin_sets": garmin_sets_data,
                }
            )

        # 4. Сон за последние семь дней
        seven_days_ago = datetime.utcnow() - timedelta(days=7)

        sleep_sessions = (
            self.db.query(SleepSession, DataSource)
            .join(DataSource, DataSource.id == SleepSession.source_id)
            .filter(
                SleepSession.user_id == owner_id,
                SleepSession.started_at >= seven_days_ago,
            )
            .order_by(desc(SleepSession.started_at))
            .all()
        )

        sleep_data = [
            {
                "started_at": (
                    session.started_at.isoformat()
                    if session.started_at
                    else None
                ),
                "duration_minutes": seconds_to_minutes(
                    session.duration_seconds
                ),
                "sleep_score": session.sleep_score,
                "deep_sleep_minutes": seconds_to_minutes(
                    session.deep_sleep_seconds
                ),
                "light_sleep_minutes": seconds_to_minutes(
                    session.light_sleep_seconds
                ),
                "rem_sleep_minutes": seconds_to_minutes(
                    session.rem_sleep_seconds
                ),
                "awake_minutes": seconds_to_minutes(
                    session.awake_seconds
                ),
                "source": source.code,
                "measured_at": (
                    session.ended_at.isoformat()
                    if session.ended_at
                    else session.started_at.isoformat()
                ),
            }
            for session, source in sleep_sessions
        ]

        # 5. Метрики здоровья за последние семь дней
        health_measurements = (
            self.db.query(HealthMeasurement, DataSource)
            .join(DataSource, DataSource.id == HealthMeasurement.source_id)
            .filter(
                HealthMeasurement.user_id == owner_id,
                HealthMeasurement.measured_at >= seven_days_ago,
            )
            .order_by(desc(HealthMeasurement.measured_at))
            .limit(200)
            .all()
        )

        health_data = [
            {
                "metric_type": measurement.metric_type,
                "value": (
                    measurement.value_numeric
                    if measurement.value_numeric is not None
                    else measurement.value_text
                ),
                "unit": measurement.unit,
                "source": source.code,
                "measured_at": (
                    measurement.measured_at.isoformat()
                    if measurement.measured_at
                    else None
                ),
            }
            for measurement, source in health_measurements
            if not measurement.metric_type.startswith("wellbeing_")
        ]
        wellbeing_by_date = {}
        for measurement, source in health_measurements:
            if not measurement.metric_type.startswith("wellbeing_"):
                continue
            measured_at = measurement.measured_at
            if measured_at is None:
                continue
            day = measured_at.date().isoformat()
            day_entry = wellbeing_by_date.setdefault(day, {})
            day_entry[measurement.metric_type.removeprefix("wellbeing_")] = {
                "value": (
                    measurement.value_numeric
                    if measurement.value_numeric is not None
                    else measurement.value_text
                ),
                "unit": measurement.unit,
                "source": source.code,
                "measured_at": measured_at.isoformat(),
            }
        daily_health_rows = (
            self.db.query(DailyHealthSummary, DataSource)
            .join(DataSource, DataSource.id == DailyHealthSummary.source_id)
            .filter(
                DailyHealthSummary.user_id == owner_id,
                DailyHealthSummary.metric_date >= seven_days_ago.date(),
            )
            .order_by(desc(DailyHealthSummary.metric_date))
            .limit(14)
            .all()
        )
        daily_health_data = [
            {
                "date": summary.metric_date.isoformat(),
                "source": source.code,
                "measurements": {
                    key: {
                        "value": value,
                        "unit": unit,
                        "source": source.code,
                        "measured_at": summary.metric_date.isoformat(),
                    }
                    for key, value, unit in (
                        ("steps", summary.steps, "шагов"),
                        ("total_calories", summary.total_calories, "ккал"),
                        ("active_calories", summary.active_calories, "ккал"),
                        (
                            "resting_heart_rate",
                            summary.resting_heart_rate,
                            "уд/мин",
                        ),
                        (
                            "average_heart_rate",
                            summary.average_heart_rate,
                            "уд/мин",
                        ),
                        (
                            "minimum_heart_rate",
                            summary.minimum_heart_rate,
                            "уд/мин",
                        ),
                        (
                            "maximum_heart_rate",
                            summary.maximum_heart_rate,
                            "уд/мин",
                        ),
                        (
                            "average_stress_level",
                            summary.average_stress_level,
                            "баллы",
                        ),
                    )
                    if value is not None
                },
            }
            for summary, source in daily_health_rows
        ]

        return {
            "athlete_profile": profile_data,
            "recent_observations": observations_data,
            "recent_workouts": workouts_data,
            "sleep_history": sleep_data,
            "health_metrics": health_data,
            "daily_health_history": daily_health_data,
            "wellbeing_history": [
                {"date": day, "measurements": measurements}
                for day, measurements in sorted(
                    wellbeing_by_date.items(),
                    reverse=True,
                )
            ],
        }

    @staticmethod
    def _garmin_details_context(workout: Workout) -> dict | None:
        details = workout.garmin_details
        if details is None:
            return None

        return {
            "aerobic_training_effect": details.aerobic_training_effect,
            "anaerobic_training_effect": details.anaerobic_training_effect,
            "training_benefit": details.training_benefit,
            "min_elevation_meters": details.min_elevation_meters,
            "max_elevation_meters": details.max_elevation_meters,
            "avg_elevation_meters": details.avg_elevation_meters,
            "min_temperature_celsius": details.min_temperature_celsius,
            "max_temperature_celsius": details.max_temperature_celsius,
            "avg_temperature_celsius": details.avg_temperature_celsius,
            "hr_zone_1_seconds": details.hr_zone_1_seconds,
            "hr_zone_2_seconds": details.hr_zone_2_seconds,
            "hr_zone_3_seconds": details.hr_zone_3_seconds,
            "hr_zone_4_seconds": details.hr_zone_4_seconds,
            "hr_zone_5_seconds": details.hr_zone_5_seconds,
            "hr_zones": details.hr_zones,
            "resource_status": {
                "summary": details.summary_status,
                "activity_details": details.activity_details_status,
                "weather": details.weather_status,
                "hr_zones": details.hr_zones_status,
                "exercise_sets": details.exercise_sets_status,
            },
            "fetched_at": (
                details.fetched_at.isoformat()
                if details.fetched_at
                else None
            ),
        }
