import boto3
import os
import uuid
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "")
SCHEDULE_TABLE = os.getenv("SCHEDULE_TABLE", "StudentSchedules")
LOG_TABLE = os.getenv("LOG_TABLE", "LabMonitorLogs")

print("MONITOR AWS_REGION:", AWS_REGION)
print("MONITOR SCHEDULE_TABLE:", SCHEDULE_TABLE)
print("MONITOR LOG_TABLE:", LOG_TABLE)

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
ec2 = boto3.client("ec2", region_name=AWS_REGION)
sns = boto3.client("sns", region_name=AWS_REGION)

schedule_table = dynamodb.Table(SCHEDULE_TABLE)
log_table = dynamodb.Table(LOG_TABLE)


def send_sns_alert(student_id, instance_id, current_hour, start_hour, end_hour):
    if not SNS_TOPIC_ARN:
        return "SNS_TOPIC_ARN is missing in .env file"

    subject = "EC2 Lab Instance Running Outside Allowed Hours"

    message = f"""
Alert: Student EC2 instance is running outside allowed lab hours.

Student ID: {student_id}
Instance ID: {instance_id}
Current Hour: {current_hour}
Allowed Hours: {start_hour}:00 to {end_hour}:00

Action Required:
Please review the instance usage and stop the instance if needed.

Automated Lab Resource Monitor
"""

    sns.publish(
        TopicArn=SNS_TOPIC_ARN,
        Subject=subject,
        Message=message
    )

    return "SNS alert sent successfully"


def write_log(student_id, instance_id, status, message):
    try:
        log_table.put_item(
            Item={
                "log_id": str(uuid.uuid4()),
                "student_id": student_id,
                "instance_id": instance_id,
                "status": status,
                "message": message,
                "timestamp": datetime.now().isoformat()
            }
        )
    except Exception as e:
        print("Error writing log:", e)


def check_lab_instances():
    try:
        response = schedule_table.scan()
        schedules = response.get("Items", [])
    except Exception as e:
        return f"Error reading schedules from DynamoDB: {e}"

    if not schedules:
        return "No student schedules found."

    current_hour = datetime.now().hour
    checked_count = 0
    alert_count = 0

    for schedule in schedules:
        student_id = schedule.get("student_id")
        instance_id = schedule.get("instance_id")
        start_hour = int(schedule.get("start_hour", 9))
        end_hour = int(schedule.get("end_hour", 17))

        if not student_id or not instance_id:
            continue

        try:
            ec2_response = ec2.describe_instances(
                InstanceIds=[instance_id]
            )

            instance_state = ec2_response["Reservations"][0]["Instances"][0]["State"]["Name"]

            if instance_state == "running":
                if current_hour < start_hour or current_hour >= end_hour:
                    sns_result = send_sns_alert(
                        student_id,
                        instance_id,
                        current_hour,
                        start_hour,
                        end_hour
                    )

                    write_log(
                        student_id,
                        instance_id,
                        "ALERT",
                        f"Instance running outside allowed hours. {sns_result}"
                    )

                    alert_count += 1
                else:
                    write_log(
                        student_id,
                        instance_id,
                        "OK",
                        "Instance running within allowed lab hours."
                    )
            else:
                write_log(
                    student_id,
                    instance_id,
                    "STOPPED",
                    f"Instance is currently {instance_state}."
                )

            checked_count += 1

        except Exception as e:
            write_log(
                student_id,
                instance_id,
                "ERROR",
                str(e)
            )

    return f"Monitoring completed. Checked {checked_count} instances. Alerts sent: {alert_count}."