"""Reject realistic mistakes in rendered ECS contracts, without talking to AWS."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from policy import PolicyError, validate_config, validate_definitions, validate_inputs
from render_and_check import render


class SafetyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = json.loads((ROOT / "ecs/lab.json").read_text(encoding="utf-8"))
        binary = ROOT / ".tools" / ("ecspresso.exe" if os.name == "nt" else "ecspresso")
        cls.task, cls.service = render(binary)

    def setUp(self):
        self.task = deepcopy(type(self).task)
        self.service = deepcopy(type(self).service)
        self.lab = deepcopy(type(self).lab)

    def rejects(self):
        with self.assertRaises(PolicyError):
            validate_definitions(self.task, self.service, self.lab)

    def test_rendered_fixture_is_accepted(self):
        validate_definitions(self.task, self.service, self.lab)

    def test_running_tasks_are_rejected(self):
        for count in (1, 2, -1, False):
            with self.subTest(count=count):
                self.service["desiredCount"] = count
                self.rejects()

    def test_public_task_ip_is_rejected(self):
        self.service["networkConfiguration"]["awsvpcConfiguration"]["assignPublicIp"] = "ENABLED"
        self.rejects()

    def test_unknown_network_ids_are_rejected(self):
        self.service["networkConfiguration"]["awsvpcConfiguration"]["subnets"] = ["subnet-12345678901234567"]
        self.rejects()

    def test_ecs_exec_is_rejected(self):
        self.service["enableExecuteCommand"] = True
        self.rejects()

    def test_mutable_image_tag_is_rejected(self):
        self.task["containerDefinitions"][0]["image"] = "example.invalid/portfolio-api:latest"
        self.rejects()

    def test_root_user_is_rejected(self):
        for user in ("root", "0", "0:0", "10001:0", "0:10001"):
            with self.subTest(user=user):
                self.task["containerDefinitions"][0]["user"] = user
                self.rejects()

    def test_writable_root_filesystem_is_rejected(self):
        self.task["containerDefinitions"][0]["readonlyRootFilesystem"] = False
        self.rejects()

    def test_privileged_mode_is_rejected(self):
        self.task["containerDefinitions"][0]["privileged"] = True
        self.rejects()

    def test_added_linux_capabilities_are_rejected(self):
        self.task["containerDefinitions"][0]["linuxParameters"]["capabilities"]["add"] = ["SYS_PTRACE"]
        self.rejects()

    def test_secret_references_are_rejected(self):
        self.task["containerDefinitions"][0]["secrets"] = [{"name": "TOKEN", "valueFrom": "placeholder"}]
        self.rejects()

    def test_credentials_in_environment_are_rejected(self):
        self.task["containerDefinitions"][0]["environment"].append({"name": "AWS_ACCESS_KEY_ID", "value": "placeholder"})
        self.rejects()

    def test_unbounded_or_changed_sizing_is_rejected(self):
        self.task["cpu"], self.task["memory"] = "4096", "8192"
        self.rejects()

    def test_automatic_log_group_creation_is_rejected(self):
        self.task["containerDefinitions"][0]["logConfiguration"]["options"]["awslogs-create-group"] = "true"
        self.rejects()

    def test_unknown_log_destination_is_rejected(self):
        self.task["containerDefinitions"][0]["logConfiguration"]["options"]["awslogs-group"] = "/ecs/unreviewed"
        self.rejects()

    def test_extra_sidecars_are_rejected(self):
        self.task["containerDefinitions"].append(deepcopy(self.task["containerDefinitions"][0]))
        self.rejects()

    def test_disabled_rollback_is_rejected(self):
        self.service["deploymentConfiguration"]["deploymentCircuitBreaker"]["rollback"] = False
        self.rejects()

    def test_execution_and_application_role_confusion_is_rejected(self):
        self.task["taskRoleArn"] = self.task["executionRoleArn"]
        self.rejects()

    def test_unknown_listener_port_is_rejected(self):
        self.service["loadBalancers"][0]["containerPort"] = 22
        self.rejects()

    def test_host_volume_is_rejected(self):
        self.task["volumes"][0]["host"] = {"sourcePath": "/"}
        self.rejects()

    def test_real_account_fixture_is_rejected(self):
        self.lab["account_id"] = "123456789012"
        with self.assertRaises(PolicyError):
            validate_inputs(self.lab)

    def test_real_image_fixture_is_rejected(self):
        self.lab["image"] = "123456789012.dkr.ecr.ap-northeast-2.amazonaws.com/app@sha256:" + "a" * 64
        with self.assertRaises(PolicyError):
            validate_inputs(self.lab)

    def test_cloud_lookup_plugin_is_rejected_before_rendering(self):
        config = json.loads((ROOT / "ecspresso.json").read_text(encoding="utf-8"))
        config["plugins"] = [{"name": "ssm"}]
        with self.assertRaises(PolicyError):
            validate_config(config)

    def test_child_process_receives_no_user_aws_configuration(self):
        calls = []
        answers = ["ecspresso v3.0.0\n", json.dumps(self.task), json.dumps(self.service)]

        def record(command, **kwargs):
            calls.append((command[1:], kwargs["env"]))
            return subprocess.CompletedProcess(command, 0, stdout=answers[len(calls) - 1], stderr="")

        with patch.dict(os.environ, {
            "AWS_ACCESS_KEY_ID": "test-must-not-be-forwarded", "AWS_PROFILE": "test-must-not-be-forwarded",
            "AWS_WEB_IDENTITY_TOKEN_FILE": "test-must-not-be-forwarded",
            "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI": "test-must-not-be-forwarded",
            "ECSPRESSO_CONFIG": "test-must-not-be-forwarded",
        }), patch("render_and_check.subprocess.run", side_effect=record):
            render(ROOT / ".tools/ecspresso")
        self.assertEqual([command for command, _ in calls], [
            ["version"], ["--config", "ecspresso.json", "render", "taskdef"],
            ["--config", "ecspresso.json", "render", "servicedef"],
        ])
        for _, child in calls:
            self.assertFalse(any(key in child for key in (
                "AWS_ACCESS_KEY_ID", "AWS_PROFILE", "AWS_WEB_IDENTITY_TOKEN_FILE",
                "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI", "ECSPRESSO_CONFIG")))
            self.assertEqual(child["AWS_EC2_METADATA_DISABLED"], "true")
            self.assertEqual(child["HOME"], child["USERPROFILE"])
            self.assertEqual(child["AWS_CONFIG_FILE"], child["AWS_SHARED_CREDENTIALS_FILE"])


if __name__ == "__main__":
    unittest.main()
