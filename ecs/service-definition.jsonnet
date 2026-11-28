local lab = import 'lab.json';
{
  serviceName: lab.name,
  desiredCount: 0,
  launchType: 'FARGATE',
  platformVersion: '1.4.0',
  schedulingStrategy: 'REPLICA',
  deploymentController: { type: 'ECS' },
  deploymentConfiguration: {
    minimumHealthyPercent: 100,
    maximumPercent: 200,
    deploymentCircuitBreaker: { enable: true, rollback: true },
  },
  enableExecuteCommand: false,
  enableECSManagedTags: true,
  propagateTags: 'SERVICE',
  healthCheckGracePeriodSeconds: 60,
  networkConfiguration: {
    awsvpcConfiguration: {
      assignPublicIp: 'DISABLED',
      subnets: lab.private_subnet_ids,
      securityGroups: [lab.security_group_id],
    },
  },
  loadBalancers: [{
    containerName: 'api',
    containerPort: 8080,
    targetGroupArn: 'arn:aws:elasticloadbalancing:' + lab.region + ':' + lab.account_id + ':targetgroup/' + lab.target_group_name + '/' + lab.target_group_id,
  }],
  tags: [{ key: 'Purpose', value: 'AI-assisted-personal-lab' }],
}
