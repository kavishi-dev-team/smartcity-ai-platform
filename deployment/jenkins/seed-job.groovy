import jenkins.model.*
import hudson.plugins.git.*
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition

def instance = Jenkins.get()
def jobName = "SmartCity-AI-Platform-CI-CD"

if (instance.getItem(jobName) == null) {
    println("--> Provisioning pipeline job: ${jobName}")
    WorkflowJob job = instance.createProject(WorkflowJob.class, jobName)
    job.setDescription("Automated CI/CD Pipeline for Smart City AI Platform (FastAPI, Pytest, Docker, Prometheus/Grafana Validation & AWS EC2 Deployment)")

    def repoUrl = System.getenv("SMARTCITY_GIT_REPO") ?: "https://github.com/kavishi-dev-team/smartcity-ai-platform.git"
    def scm = new GitSCM(
        GitSCM.createRepoList(repoUrl, null),
        [new BranchSpec("*/main")],
        null,
        null,
        []
    )

    def flowDefinition = new CpsScmFlowDefinition(scm, "Jenkinsfile")
    flowDefinition.setLightweight(true)
    job.setDefinition(flowDefinition)
    job.save()
    instance.save()
    println("--> Pipeline job '${jobName}' created successfully.")
} else {
    println("--> Pipeline job '${jobName}' already exists.")
}
