"""Offline portfolio policy, deliberately rejecting real environment identifiers."""
from __future__ import annotations

import re


class PolicyError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PolicyError(message)


def validate_config(config: dict) -> None:
    require(config == {
        "required_version": "= 3.0.0", "region": "ap-northeast-2",
        "cluster": "portfolio-lab-cluster", "service": "portfolio-lab-api",
        "task_definition": "ecs/task-definition.jsonnet",
        "service_definition": "ecs/service-definition.jsonnet", "timeout": "30s",
    }, "Only the fixed offline ecspresso config is allowed; plugins, AWS lookups and external definition paths are forbidden.")


def validate_inputs(lab: dict) -> None:
    require(set(lab) == {
        "account_id", "region", "name", "image", "private_subnet_ids",
        "security_group_id", "target_group_name", "target_group_id",
    }, "Lab input keys must match the documented fixture contract.")
    require(lab["account_id"] == "000000000000", "Only the all-zero placeholder account is allowed.")
    require(lab["region"] == "ap-northeast-2", "The offline fixture uses ap-northeast-2.")
    require(lab["name"] == "portfolio-lab-api", "Only the explicit portfolio lab service name is allowed.")
    require(lab["image"] == "example.invalid/portfolio-api@sha256:" + "0" * 64,
            "The image must be the reserved .invalid placeholder with an all-zero digest.")
    require(lab["private_subnet_ids"] == ["subnet-00000000000000001", "subnet-00000000000000002"],
            "Only the two documented placeholder subnets are allowed.")
    require(lab["security_group_id"] == "sg-00000000000000001", "Only the placeholder security group is allowed.")
    require(lab["target_group_name"] == "portfolio-lab-api" and lab["target_group_id"] == "0" * 16,
            "Only the placeholder target group is allowed.")


def validate_definitions(task: dict, service: dict, lab: dict) -> None:
    validate_inputs(lab)
    require(type(service.get("desiredCount")) is int and service["desiredCount"] == 0,
            "The lab must never request running tasks: desiredCount must be integer zero.")
    require(service.get("launchType") == "FARGATE" and task.get("requiresCompatibilities") == ["FARGATE"],
            "Both definitions must select Fargate.")
    require(task.get("networkMode") == "awsvpc", "Fargate networking must use awsvpc.")
    require(task.get("cpu") == "256" and task.get("memory") == "512", "Use the documented 0.25 vCPU / 512 MiB lab sizing.")
    require(task.get("runtimePlatform") == {"cpuArchitecture": "X86_64", "operatingSystemFamily": "LINUX"},
            "The application image contract requires Linux amd64.")
    network = service.get("networkConfiguration", {}).get("awsvpcConfiguration", {})
    require(network.get("assignPublicIp") == "DISABLED", "A task may not receive a public IP.")
    require(network.get("subnets") == lab["private_subnet_ids"] and network.get("securityGroups") == [lab["security_group_id"]],
            "Only the two placeholder private subnets and dedicated security group are allowed.")
    require(service.get("enableExecuteCommand") is False, "Remote ECS Exec must remain disabled.")
    deployment = service.get("deploymentConfiguration", {})
    require(deployment.get("deploymentCircuitBreaker") == {"enable": True, "rollback": True},
            "A rolling deployment needs the documented rollback circuit breaker.")
    require(deployment.get("minimumHealthyPercent") == 100 and deployment.get("maximumPercent") == 200,
            "Keep the documented rolling deployment availability limits.")
    require(service.get("deploymentController") == {"type": "ECS"}, "This lab models ECS rolling deployments only.")
    require(task.get("executionRoleArn") == "arn:aws:iam::000000000000:role/portfolio-lab-task-execution" and
            task.get("taskRoleArn") == "arn:aws:iam::000000000000:role/portfolio-lab-app",
            "Task and execution roles must be separate placeholder roles.")
    containers = task.get("containerDefinitions", [])
    require(len(containers) == 1, "The lab permits one application container, without unreviewed sidecars.")
    container = containers[0]
    require(container.get("name") == "api" and container.get("image") == lab["image"], "Use the documented container and placeholder image.")
    require(container.get("essential") is True, "The API must be an essential container.")
    require(bool(re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", container.get("user", ""))), "Run the app with explicit non-root UID and GID.")
    require(container.get("readonlyRootFilesystem") is True and not container.get("privileged", False),
            "The container needs a read-only root filesystem without privileged mode.")
    require(container.get("linuxParameters", {}).get("capabilities") == {"drop": ["ALL"]}, "Drop all Linux capabilities.")
    require(not container.get("secrets") and not container.get("repositoryCredentials"), "No secrets or registry credentials belong in this offline lab.")
    require(container.get("environment") == [{"name": "APP_ENV", "value": "lab"}, {"name": "PORT", "value": "8080"}],
            "Only the two non-secret application settings are allowed.")
    require(task.get("volumes") == [{"name": "scratch"}] and container.get("mountPoints") == [
        {"sourceVolume": "scratch", "containerPath": "/tmp", "readOnly": False}],
        "Only an ephemeral /tmp scratch volume is permitted.")
    ports = container.get("portMappings", [])
    require(len(ports) == 1 and ports[0].get("containerPort") == 8080 and ports[0].get("protocol") == "tcp",
            "Only TCP application port 8080 is exposed.")
    logs = container.get("logConfiguration", {})
    require(logs.get("logDriver") == "awslogs" and logs.get("options") == {
        "awslogs-group": "/ecs/portfolio-lab-api", "awslogs-region": "ap-northeast-2", "awslogs-stream-prefix": "api",
        "mode": "non-blocking", "max-buffer-size": "1m"},
        "Log to the pre-created dedicated log group; automatic log-group creation is forbidden.")
    require(not logs.get("secretOptions"), "The logging configuration may not resolve secrets.")
    require(service.get("loadBalancers") == [{
        "containerName": "api", "containerPort": 8080,
        "targetGroupArn": "arn:aws:elasticloadbalancing:ap-northeast-2:000000000000:targetgroup/portfolio-lab-api/0000000000000000"}],
        "The service must reference the conceptual ALB target group and the application port.")
